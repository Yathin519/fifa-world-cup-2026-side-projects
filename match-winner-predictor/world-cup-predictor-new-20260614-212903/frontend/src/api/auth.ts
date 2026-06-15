import client from './client'

export interface User {
  id: string
  email: string
  username: string
  role: 'USER' | 'ADMIN'
}

export const signup = (email: string, password: string, username: string) =>
  client.post<{ user: User; token: string }>('/auth/signup', { email, password, username })

export const login = (email: string, password: string) =>
  client.post<{ user: User; token: string }>('/auth/login', { email, password })

export const logout = () =>
  client.post('/auth/logout')

export const getMe = () =>
  client.get<User>('/auth/me')
