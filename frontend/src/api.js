async function handle(res) {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail || detail;
    } catch {}
    throw new Error(detail);
  }
  return res.json();
}

export const listDocuments = () => fetch("/api/documents").then(handle);

export const uploadDocument = (file) => {
  const form = new FormData();
  form.append("file", file);
  return fetch("/api/documents", { method: "POST", body: form }).then(handle);
};

export const deleteDocument = (id) =>
  fetch(`/api/documents/${id}`, { method: "DELETE" }).then(handle);

export const askQuestion = (question, docIds, history) =>
  fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      doc_ids: docIds.length ? docIds : null,
      history,
    }),
  }).then(handle);
