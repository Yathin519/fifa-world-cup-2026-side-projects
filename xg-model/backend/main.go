package main

import (
	"crypto/rand"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"log"
	"os"
	"strings"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/golang-jwt/jwt/v5"
	"github.com/google/uuid"
	_ "github.com/lib/pq"
	"golang.org/x/crypto/bcrypt"
)

var db *sql.DB
var jwtSecret []byte

// ---------- types ----------

type Match struct {
	ID                string    `json:"id"`
	HomeTeam          string    `json:"home_team"`
	AwayTeam          string    `json:"away_team"`
	KickoffAt         time.Time `json:"kickoff_at"`
	Status            string    `json:"status"`
	ResultHomeGoals   *int      `json:"result_home_goals,omitempty"`
	ResultAwayGoals   *int      `json:"result_away_goals,omitempty"`
	ResultFirstScorer *string   `json:"result_first_scorer,omitempty"`
}

// ---------- main ----------

func main() {
	jwtSecret = []byte(os.Getenv("JWT_SECRET"))
	if len(jwtSecret) == 0 {
		jwtSecret = []byte("dev_secret_change_in_prod")
	}

	var err error
	db, err = sql.Open("postgres", os.Getenv("DATABASE_URL"))
	if err != nil {
		log.Fatal("DB open:", err)
	}
	defer db.Close()

	db.SetMaxOpenConns(25)
	db.SetMaxIdleConns(5)

	for i := 0; i < 10; i++ {
		if err = db.Ping(); err == nil {
			break
		}
		log.Printf("DB not ready, retrying (%d/10)…\n", i+1)
		time.Sleep(2 * time.Second)
	}
	if err != nil {
		log.Fatal("DB ping:", err)
	}
	log.Println("Connected to database")

	go lockJob()

	r := gin.Default()

	r.Use(corsMiddleware())

	r.GET("/health", func(c *gin.Context) { c.JSON(200, gin.H{"status": "ok"}) })

	auth := r.Group("/api/auth")
	{
		auth.POST("/register", registerHandler)
		auth.POST("/login", loginHandler)
		auth.GET("/me", requireAuth(), getMeHandler)
	}

	r.GET("/api/matches", getMatchesHandler)
	r.GET("/api/matches/:id", getMatchHandler)
	r.GET("/api/leaderboard", getLeaderboardHandler)

	// Admin endpoints (protected by ADMIN_KEY header) — for demo/testing only
	admin := r.Group("/api/admin")
	admin.Use(adminAuth())
	{
		admin.POST("/matches/:id/complete", completeMatchHandler)
		admin.POST("/matches/demo", createDemoMatchHandler)
	}

	p := r.Group("/api/predictions")
	p.Use(requireAuth())
	{
		p.POST("", createPredictionHandler)
		p.GET("", getUserPredictionsHandler)
		p.GET("/:id", getPredictionHandler)
		p.PATCH("/:id", updatePredictionHandler)
		p.POST("/:id/reveal", revealPredictionHandler)
		p.GET("/:id/verify", verifyPredictionHandler)
	}

	port := os.Getenv("PORT")
	if port == "" {
		port = "3001"
	}
	log.Printf("Starting on :%s\n", port)
	r.Run(":" + port)
}

// ---------- middleware ----------

func corsMiddleware() gin.HandlerFunc {
	return func(c *gin.Context) {
		c.Header("Access-Control-Allow-Origin", "*")
		c.Header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
		c.Header("Access-Control-Allow-Headers", "Authorization, Content-Type")
		if c.Request.Method == "OPTIONS" {
			c.AbortWithStatus(204)
			return
		}
		c.Next()
	}
}

func requireAuth() gin.HandlerFunc {
	return func(c *gin.Context) {
		h := c.GetHeader("Authorization")
		if !strings.HasPrefix(h, "Bearer ") {
			c.AbortWithStatusJSON(401, gin.H{"error": "Missing token"})
			return
		}
		token, err := jwt.Parse(h[7:], func(t *jwt.Token) (interface{}, error) {
			if _, ok := t.Method.(*jwt.SigningMethodHMAC); !ok {
				return nil, fmt.Errorf("unexpected signing method")
			}
			return jwtSecret, nil
		})
		if err != nil || !token.Valid {
			c.AbortWithStatusJSON(401, gin.H{"error": "Invalid token"})
			return
		}
		claims := token.Claims.(jwt.MapClaims)
		c.Set("user_id", claims["user_id"].(string))
		c.Next()
	}
}

// ---------- auth handlers ----------

func registerHandler(c *gin.Context) {
	var req struct {
		Email    string `json:"email" binding:"required"`
		Username string `json:"username" binding:"required"`
		Password string `json:"password" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(400, gin.H{"error": err.Error()})
		return
	}

	hash, _ := bcrypt.GenerateFromPassword([]byte(req.Password), bcrypt.DefaultCost)
	id := uuid.New().String()

	_, err := db.Exec(
		`INSERT INTO users (id, email, username, password_hash) VALUES ($1,$2,$3,$4)`,
		id, strings.ToLower(req.Email), req.Username, string(hash),
	)
	if err != nil {
		c.JSON(409, gin.H{"error": "Email or username already taken"})
		return
	}

	db.Exec(`INSERT INTO leaderboard_entries (id, user_id) VALUES ($1,$2)`, uuid.New().String(), id)

	c.JSON(201, gin.H{"token": makeToken(id), "user": gin.H{"id": id, "email": req.Email, "username": req.Username}})
}

func loginHandler(c *gin.Context) {
	var req struct {
		Email    string `json:"email" binding:"required"`
		Password string `json:"password" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(400, gin.H{"error": err.Error()})
		return
	}

	var id, passHash, username string
	err := db.QueryRow(`SELECT id, password_hash, username FROM users WHERE email = $1`, strings.ToLower(req.Email)).Scan(&id, &passHash, &username)
	if err != nil || bcrypt.CompareHashAndPassword([]byte(passHash), []byte(req.Password)) != nil {
		c.JSON(401, gin.H{"error": "Invalid credentials"})
		return
	}

	c.JSON(200, gin.H{"token": makeToken(id), "user": gin.H{"id": id, "email": strings.ToLower(req.Email), "username": username}})
}

func getMeHandler(c *gin.Context) {
	uid := c.GetString("user_id")
	var email, username string
	db.QueryRow(`SELECT email, username FROM users WHERE id = $1`, uid).Scan(&email, &username)
	c.JSON(200, gin.H{"id": uid, "email": email, "username": username})
}

// ---------- match handlers ----------

func getMatchesHandler(c *gin.Context) {
	rows, err := db.Query(`
		SELECT id, home_team, away_team, kickoff_at, status,
		       result_home_goals, result_away_goals, result_first_scorer
		FROM matches ORDER BY kickoff_at`)
	if err != nil {
		c.JSON(500, gin.H{"error": err.Error()})
		return
	}
	defer rows.Close()

	var ms []Match
	for rows.Next() {
		m := scanMatch(rows)
		ms = append(ms, m)
	}
	if ms == nil {
		ms = []Match{}
	}
	c.JSON(200, ms)
}

func getMatchHandler(c *gin.Context) {
	row := db.QueryRow(`
		SELECT id, home_team, away_team, kickoff_at, status,
		       result_home_goals, result_away_goals, result_first_scorer
		FROM matches WHERE id = $1`, c.Param("id"))
	m := scanMatch(row)
	if m.ID == "" {
		c.JSON(404, gin.H{"error": "Match not found"})
		return
	}
	c.JSON(200, m)
}

type scanner interface {
	Scan(dest ...any) error
}

func scanMatch(s scanner) Match {
	var m Match
	var rh, ra sql.NullInt64
	var rf sql.NullString
	s.Scan(&m.ID, &m.HomeTeam, &m.AwayTeam, &m.KickoffAt, &m.Status, &rh, &ra, &rf)
	if rh.Valid {
		v := int(rh.Int64)
		m.ResultHomeGoals = &v
	}
	if ra.Valid {
		v := int(ra.Int64)
		m.ResultAwayGoals = &v
	}
	if rf.Valid {
		m.ResultFirstScorer = &rf.String
	}
	return m
}

// ---------- prediction handlers ----------

func createPredictionHandler(c *gin.Context) {
	uid := c.GetString("user_id")
	var req struct {
		MatchID string                 `json:"match_id" binding:"required"`
		Payload map[string]interface{} `json:"prediction_payload" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(400, gin.H{"error": err.Error()})
		return
	}

	var kickoffAt time.Time
	err := db.QueryRow(`SELECT kickoff_at FROM matches WHERE id = $1`, req.MatchID).Scan(&kickoffAt)
	if err != nil {
		c.JSON(404, gin.H{"error": "Match not found"})
		return
	}
	if time.Now().After(kickoffAt) {
		c.JSON(409, gin.H{"error": "PREDICTION_LOCKED: kickoff has already occurred"})
		return
	}

	var existing string
	db.QueryRow(`SELECT id FROM predictions WHERE user_id=$1 AND match_id=$2`, uid, req.MatchID).Scan(&existing)
	if existing != "" {
		c.JSON(409, gin.H{"error": "You already have a prediction for this match"})
		return
	}

	canonical, _ := json.Marshal(req.Payload)
	salt := generateSalt()
	hash := computeHash(string(canonical), salt)
	id := uuid.New().String()

	_, err = db.Exec(`
		INSERT INTO predictions (id, user_id, match_id, prediction_payload, prediction_canonical, prediction_hash, salt, state)
		VALUES ($1,$2,$3,$4,$5,$6,$7,'DRAFT')`,
		id, uid, req.MatchID, canonical, string(canonical), hash, salt,
	)
	if err != nil {
		c.JSON(500, gin.H{"error": err.Error()})
		return
	}

	c.JSON(201, gin.H{"id": id, "state": "DRAFT", "prediction_hash": hash})
}

func getPredictionHandler(c *gin.Context) {
	uid := c.GetString("user_id")
	id := c.Param("id")

	var ownerID, matchID, hash, state, salt string
	var payload []byte
	var lockedAt, revealedAt sql.NullTime
	var score sql.NullInt64

	err := db.QueryRow(`
		SELECT user_id, match_id, prediction_payload, prediction_hash, state, salt, locked_at, revealed_at, score
		FROM predictions WHERE id=$1`, id,
	).Scan(&ownerID, &matchID, &payload, &hash, &state, &salt, &lockedAt, &revealedAt, &score)
	if err != nil {
		c.JSON(404, gin.H{"error": "Not found"})
		return
	}

	isOwner := ownerID == uid
	isRevealed := state == "REVEALED" || state == "SCORED"

	if !isOwner && !isRevealed {
		c.JSON(200, gin.H{
			"id":              id,
			"match_id":        matchID,
			"prediction_hash": hash,
			"state":           state,
			"visibility":      "HIDDEN",
		})
		return
	}

	resp := gin.H{
		"id":                 id,
		"user_id":            ownerID,
		"match_id":           matchID,
		"prediction_payload": json.RawMessage(payload),
		"prediction_hash":    hash,
		"state":              state,
	}
	if lockedAt.Valid {
		resp["locked_at"] = lockedAt.Time
	}
	if revealedAt.Valid {
		resp["revealed_at"] = revealedAt.Time
	}
	if score.Valid {
		resp["score"] = score.Int64
	}
	if isRevealed {
		resp["salt"] = salt
	}
	c.JSON(200, resp)
}

func getUserPredictionsHandler(c *gin.Context) {
	uid := c.GetString("user_id")
	rows, err := db.Query(`
		SELECT p.id, p.match_id, p.prediction_payload, p.prediction_hash, p.state,
		       p.locked_at, p.revealed_at, p.score,
		       m.home_team, m.away_team, m.kickoff_at, m.status,
		       m.result_home_goals, m.result_away_goals
		FROM predictions p
		JOIN matches m ON p.match_id = m.id
		WHERE p.user_id=$1 ORDER BY p.created_at DESC`, uid)
	if err != nil {
		c.JSON(500, gin.H{"error": err.Error()})
		return
	}
	defer rows.Close()

	var results []gin.H
	for rows.Next() {
		var predID, matchID, hash, state string
		var payload []byte
		var lockedAt, revealedAt sql.NullTime
		var score, rh, ra sql.NullInt64
		var homeTeam, awayTeam, matchStatus string
		var kickoffAt time.Time

		rows.Scan(&predID, &matchID, &payload, &hash, &state,
			&lockedAt, &revealedAt, &score,
			&homeTeam, &awayTeam, &kickoffAt, &matchStatus, &rh, &ra)

		entry := gin.H{
			"id":                 predID,
			"match_id":           matchID,
			"prediction_payload": json.RawMessage(payload),
			"prediction_hash":    hash,
			"state":              state,
			"match": gin.H{
				"home_team":          homeTeam,
				"away_team":          awayTeam,
				"kickoff_at":         kickoffAt,
				"status":             matchStatus,
				"result_home_goals":  nullInt64ToPtr(rh),
				"result_away_goals":  nullInt64ToPtr(ra),
			},
		}
		if lockedAt.Valid {
			entry["locked_at"] = lockedAt.Time
		}
		if revealedAt.Valid {
			entry["revealed_at"] = revealedAt.Time
		}
		if score.Valid {
			entry["score"] = score.Int64
		}
		results = append(results, entry)
	}
	if results == nil {
		results = []gin.H{}
	}
	c.JSON(200, results)
}

func updatePredictionHandler(c *gin.Context) {
	uid := c.GetString("user_id")
	id := c.Param("id")

	var state string
	err := db.QueryRow(`SELECT state FROM predictions WHERE id=$1 AND user_id=$2`, id, uid).Scan(&state)
	if err != nil {
		c.JSON(404, gin.H{"error": "Not found"})
		return
	}
	if state != "DRAFT" {
		c.JSON(409, gin.H{"error": "PREDICTION_LOCKED"})
		return
	}

	// Reject edits once kickoff has passed, even if the lock job has not run yet.
	var kickoffAt time.Time
	if err := db.QueryRow(
		`SELECT m.kickoff_at FROM matches m JOIN predictions p ON p.match_id = m.id WHERE p.id=$1`, id,
	).Scan(&kickoffAt); err == nil && time.Now().After(kickoffAt) {
		c.JSON(409, gin.H{"error": "PREDICTION_LOCKED: kickoff has already occurred"})
		return
	}

	var req struct {
		Payload map[string]interface{} `json:"prediction_payload" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(400, gin.H{"error": err.Error()})
		return
	}

	canonical, _ := json.Marshal(req.Payload)
	salt := generateSalt()
	hash := computeHash(string(canonical), salt)

	db.Exec(`
		UPDATE predictions SET prediction_payload=$1, prediction_canonical=$2, prediction_hash=$3, salt=$4
		WHERE id=$5`,
		canonical, string(canonical), hash, salt, id)

	c.JSON(200, gin.H{"state": "DRAFT", "prediction_hash": hash})
}

func revealPredictionHandler(c *gin.Context) {
	uid := c.GetString("user_id")
	id := c.Param("id")

	var state, matchID, canonical, salt string
	var payload []byte
	err := db.QueryRow(`
		SELECT state, match_id, prediction_canonical, salt, prediction_payload
		FROM predictions WHERE id=$1 AND user_id=$2`, id, uid,
	).Scan(&state, &matchID, &canonical, &salt, &payload)
	if err != nil {
		c.JSON(404, gin.H{"error": "Prediction not found or not yours"})
		return
	}

	switch state {
	case "REVEALED", "SCORED":
		c.JSON(409, gin.H{"error": "ALREADY_REVEALED"})
		return
	case "DRAFT":
		c.JSON(409, gin.H{"error": "MATCH_NOT_KICKED_OFF"})
		return
	}

	m := scanMatch(db.QueryRow(`
		SELECT id, home_team, away_team, kickoff_at, status,
		       result_home_goals, result_away_goals, result_first_scorer
		FROM matches WHERE id=$1`, matchID))
	if m.Status != "COMPLETED" {
		c.JSON(409, gin.H{"error": "MATCH_NOT_COMPLETED"})
		return
	}

	var storedHash string
	db.QueryRow(`SELECT prediction_hash FROM predictions WHERE id=$1`, id).Scan(&storedHash)
	verified := computeHash(canonical, salt) == storedHash

	points := scorePredict(payload, m)

	now := time.Now()
	db.Exec(`UPDATE predictions SET state='SCORED', revealed_at=$1, score=$2 WHERE id=$3`, now, points, id)
	db.Exec(`
		UPDATE leaderboard_entries
		SET total_points=total_points+$1,
		    predictions_total=predictions_total+1,
		    predictions_correct=predictions_correct+$2,
		    last_updated=NOW()
		WHERE user_id=$3`,
		points, btoi(points > 0), uid)
	db.Exec(`INSERT INTO prediction_audit_log (id, prediction_id, action, user_id) VALUES ($1,$2,'REVEALED',$3)`,
		uuid.New().String(), id, uid)

	c.JSON(200, gin.H{
		"state":              "SCORED",
		"prediction_payload": json.RawMessage(payload),
		"prediction_hash":    storedHash,
		"salt":               salt,
		"verified":           verified,
		"score":              points,
		"revealed_at":        now,
		"match": gin.H{
			"home_team":           m.HomeTeam,
			"away_team":           m.AwayTeam,
			"result_home_goals":   m.ResultHomeGoals,
			"result_away_goals":   m.ResultAwayGoals,
			"result_first_scorer": m.ResultFirstScorer,
		},
	})
}

func verifyPredictionHandler(c *gin.Context) {
	id := c.Param("id")
	var state, canonical, salt, hash string
	var payload []byte
	err := db.QueryRow(`
		SELECT state, prediction_canonical, salt, prediction_hash, prediction_payload
		FROM predictions WHERE id=$1`, id,
	).Scan(&state, &canonical, &salt, &hash, &payload)
	if err != nil {
		c.JSON(404, gin.H{"error": "Not found"})
		return
	}
	if state != "REVEALED" && state != "SCORED" {
		c.JSON(403, gin.H{"error": "Prediction not yet revealed"})
		return
	}
	computed := computeHash(canonical, salt)
	c.JSON(200, gin.H{
		"prediction_id":   id,
		"prediction_hash": hash,
		"salt":            salt,
		"computed_hash":   computed,
		"verified":        computed == hash,
		"payload":         json.RawMessage(payload),
	})
}

func getLeaderboardHandler(c *gin.Context) {
	rows, err := db.Query(`
		SELECT u.id, u.username, l.total_points, l.predictions_correct, l.predictions_total
		FROM leaderboard_entries l
		JOIN users u ON l.user_id = u.id
		ORDER BY l.total_points DESC, l.predictions_correct DESC LIMIT 100`)
	if err != nil {
		c.JSON(500, gin.H{"error": err.Error()})
		return
	}
	defer rows.Close()

	var board []gin.H
	rank := 1
	for rows.Next() {
		var userID, username string
		var points, correct, total int
		rows.Scan(&userID, &username, &points, &correct, &total)
		acc := 0.0
		if total > 0 {
			acc = float64(correct) / float64(total)
		}
		board = append(board, gin.H{
			"rank":                rank,
			"user_id":             userID,
			"username":            username,
			"total_points":        points,
			"predictions_correct": correct,
			"predictions_total":   total,
			"accuracy":            acc,
		})
		rank++
	}
	if board == nil {
		board = []gin.H{}
	}
	c.JSON(200, board)
}

// ---------- admin handlers ----------

func adminAuth() gin.HandlerFunc {
	return func(c *gin.Context) {
		key := os.Getenv("ADMIN_KEY")
		if key == "" {
			key = "dev_admin_key"
		}
		if c.GetHeader("X-Admin-Key") != key {
			c.AbortWithStatusJSON(403, gin.H{"error": "Forbidden"})
			return
		}
		c.Next()
	}
}

func completeMatchHandler(c *gin.Context) {
	matchID := c.Param("id")
	var req struct {
		HomeGoals   int    `json:"home_goals"`
		AwayGoals   int    `json:"away_goals"`
		FirstScorer string `json:"first_scorer"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(400, gin.H{"error": err.Error()})
		return
	}
	_, err := db.Exec(
		`UPDATE matches SET status='COMPLETED', result_home_goals=$1, result_away_goals=$2, result_first_scorer=$3 WHERE id=$4`,
		req.HomeGoals, req.AwayGoals, req.FirstScorer, matchID,
	)
	if err != nil {
		c.JSON(500, gin.H{"error": err.Error()})
		return
	}
	c.JSON(200, gin.H{"status": "COMPLETED", "match_id": matchID})
}

func createDemoMatchHandler(c *gin.Context) {
	id := uuid.New().String()
	_, err := db.Exec(
		`INSERT INTO matches (id, home_team, away_team, kickoff_at, status) VALUES ($1,'Demo Team A','Demo Team B', NOW() + INTERVAL '90 seconds','SCHEDULED')`,
		id,
	)
	if err != nil {
		c.JSON(500, gin.H{"error": err.Error()})
		return
	}
	c.JSON(201, gin.H{"id": id, "home_team": "Demo Team A", "away_team": "Demo Team B", "note": "Kicks off in 90 seconds"})
}

// ---------- background job ----------

func lockJob() {
	ticker := time.NewTicker(30 * time.Second)
	defer ticker.Stop()
	for range ticker.C {
		res, err := db.Exec(`
			UPDATE predictions
			SET state='LOCKED', locked_at=NOW()
			FROM matches
			WHERE predictions.match_id = matches.id
			  AND predictions.state = 'DRAFT'
			  AND matches.kickoff_at <= NOW()`)
		if err != nil {
			log.Println("lockJob error:", err)
			continue
		}
		if n, _ := res.RowsAffected(); n > 0 {
			log.Printf("lockJob: locked %d predictions\n", n)
		}
	}
}

// ---------- helpers ----------

func computeHash(canonical, salt string) string {
	h := sha256.Sum256([]byte(canonical + "|" + salt))
	return "sha256:" + hex.EncodeToString(h[:])
}

func generateSalt() string {
	b := make([]byte, 32)
	rand.Read(b)
	return hex.EncodeToString(b)
}

func makeToken(userID string) string {
	t := jwt.NewWithClaims(jwt.SigningMethodHS256, jwt.MapClaims{
		"user_id": userID,
		"exp":     time.Now().Add(7 * 24 * time.Hour).Unix(),
	})
	s, _ := t.SignedString(jwtSecret)
	return s
}

func scorePredict(payload []byte, m Match) int {
	var p map[string]interface{}
	json.Unmarshal(payload, &p)
	pts := 0
	if m.ResultHomeGoals == nil || m.ResultAwayGoals == nil {
		return 0
	}
	ph := toInt(p["home_goals"])
	pa := toInt(p["away_goals"])
	if matchOutcome(ph, pa) == matchOutcome(*m.ResultHomeGoals, *m.ResultAwayGoals) {
		pts += 3
	}
	if ph == *m.ResultHomeGoals && pa == *m.ResultAwayGoals {
		pts += 2
	}
	if m.ResultFirstScorer != nil {
		if scorer, ok := p["first_scorer"].(string); ok {
			if strings.EqualFold(scorer, *m.ResultFirstScorer) {
				pts += 5
			}
		}
	}
	return pts
}

func matchOutcome(h, a int) string {
	if h > a {
		return "HOME"
	}
	if a > h {
		return "AWAY"
	}
	return "DRAW"
}

func toInt(v interface{}) int {
	if f, ok := v.(float64); ok {
		return int(f)
	}
	return 0
}

func btoi(b bool) int {
	if b {
		return 1
	}
	return 0
}

func nullInt64ToPtr(n sql.NullInt64) interface{} {
	if n.Valid {
		v := int(n.Int64)
		return v
	}
	return nil
}
