import axios from "axios";

export const apiClient = axios.create({
  baseURL: "/api/v1",
  timeout: 60000,
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const detail = error?.response?.data?.detail;
    const message = detail?.message || error?.response?.data?.message || error.message || "Request failed";
    return Promise.reject(new Error(message));
  }
);

export function fileUrl(path: string): string {
  return path.startsWith("http") ? path : path;
}
