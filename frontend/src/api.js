// api.js — Petite couche d'accès à l'API REST du backend.
//
// En développement, le frontend (Vite, port 5173) et le backend (FastAPI, port
// 8000) sont sur des origines différentes : on préfixe donc les URL par
// http://localhost:8000. En production, le front est servi par FastAPI lui-même
// (même origine), donc BASE est vide.
const BASE = import.meta.env.DEV ? 'http://localhost:8000' : ''

// Fonction générique : envoie une requête et renvoie le JSON, ou lève une erreur
// enrichie du message renvoyé par l'API (utile pour afficher la règle de la série).
async function requete(chemin, options = {}) {
  const reponse = await fetch(BASE + chemin, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!reponse.ok) {
    let detail = reponse.statusText
    try {
      const corps = await reponse.json()
      detail = corps.detail || detail
    } catch (_) { /* pas de corps JSON */ }
    const err = new Error(detail)
    err.statut = reponse.status
    throw err
  }
  if (reponse.status === 204) return null
  return reponse.json()
}

// Raccourcis par verbe HTTP.
export const api = {
  get: (chemin) => requete(chemin),
  post: (chemin, corps) => requete(chemin, { method: 'POST', body: corps ? JSON.stringify(corps) : undefined }),
  patch: (chemin, corps) => requete(chemin, { method: 'PATCH', body: JSON.stringify(corps) }),
  del: (chemin) => requete(chemin, { method: 'DELETE' }),
  base: BASE,
}
