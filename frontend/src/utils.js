// utils.js — Petites fonctions utilitaires partagées (formatage en français).

const JOURS = ['dimanche', 'lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi']
const MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet',
  'août', 'septembre', 'octobre', 'novembre', 'décembre']

// "vendredi 3 juillet 2026"
export function dateFrancaise(d) {
  const date = typeof d === 'string' ? new Date(d + 'T00:00:00') : d
  return `${JOURS[date.getDay()]} ${date.getDate()} ${MOIS[date.getMonth()]} ${date.getFullYear()}`
}

// "3 juil." — version courte pour les listes.
export function dateCourte(d) {
  const date = typeof d === 'string' ? new Date(d + 'T00:00:00') : d
  return `${date.getDate()} ${MOIS[date.getMonth()].slice(0, 4)}.`
}

// Date du jour au format ISO (AAAA-MM-JJ), pour envoyer au backend.
export function isoAujourdhui() {
  return new Date().toISOString().slice(0, 10)
}

// Formate un nombre d'heures à la française (virgule décimale).
export function formatHeures(x) {
  if (x == null) return '—'
  return Number(x).toLocaleString('fr-FR')
}
