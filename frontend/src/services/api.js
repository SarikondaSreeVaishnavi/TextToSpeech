export const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

export async function request(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "Request failed");
  return data;
}

export const uploadBook = (file, onProgress) => new Promise((resolve, reject) => {
  const xhr = new XMLHttpRequest();
  xhr.open("POST", `${API_URL}/api/books/upload`);
  xhr.upload.onprogress = event => {
    if (event.lengthComputable) onProgress?.(Math.round(event.loaded / event.total * 100));
  };
  xhr.onload = () => {
    const data = JSON.parse(xhr.responseText);
    if (xhr.status >= 200 && xhr.status < 300) resolve(data);
    else reject(new Error(data.detail || "Upload failed"));
  };
  xhr.onerror = () => reject(new Error("Upload connection failed"));
  const form = new FormData();
  form.append("file", file);
  xhr.send(form);
});
