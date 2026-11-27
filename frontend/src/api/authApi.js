import { http } from "./http";

export const login = (username, password) =>
  http("/api/auth/login", { method: "POST", body: JSON.stringify({ username, password }) });

export const register = (username, password) =>
  http("/api/auth/register", { method: "POST", body: JSON.stringify({ username, password }) });

export const getUsers = () => http("/api/admin/users");

export const getActiveModel = () => http("/api/admin/model");

export const setActiveModel = (model) =>
  http("/api/admin/model", { method: "PUT", body: JSON.stringify({ model }) });

export const changeRole = (id, role) =>
  http(`/api/admin/users/${id}/role`, { method: "PUT", body: JSON.stringify({ role }) });

export const deleteUser = (id) => http(`/api/admin/users/${id}`, { method: "DELETE" });

export const googleLogin = (credential) =>
  http("/api/auth/google", { method: "POST", body: JSON.stringify({ credential }) });