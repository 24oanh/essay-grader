import { http } from "./http";

export const scoreEssay = (text, assignmentId = null) =>
  http("/api/essays/score", { method: "POST", body: JSON.stringify({ text, assignmentId }) });

export const getHistory = () => http("/api/essays");
export const extractFileText = (file) => {
  const form = new FormData();
  form.append("file", file);
  return http("/api/essays/extract", { method: "POST", body: form });
};
export const getHistoryDetail = (id) => http(`/api/essays/${id}`);
export const deleteHistory = (id) => http(`/api/essays/${id}`, { method: "DELETE" });
export const clearHistory = () => http("/api/essays", { method: "DELETE" });
export const resubmitEssay = (id, text) => http(`/api/essays/${id}/resubmit`, { method: "POST", body: JSON.stringify({ text }) });
export const getProgress = (id) => http(`/api/essays/${id}/progress`);