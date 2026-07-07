// Bibliotheque.jsx — La table de TOUTES les ressources du plan.
// Filtres par compétence et par type, recherche par nom, badge « ressource
// principale », gratuit/payant, case favori (étoile).
import React, { useEffect, useMemo, useState } from 'react'
import { api } from '../api.js'

const LIBELLE_TYPE = {
  livre: '📕 Livre', video: '🎬 Vidéo', cours: '🎓 Cours',
  plateforme: '🧩 Plateforme', documentation: '📄 Documentation',
}

export default function Bibliotheque() {
  const [ressources, setRessources] = useState([])
  const [competence, setCompetence] = useState('')
  const [type, setType] = useState('')
  const [recherche, setRecherche] = useState('')
  const [favorisSeuls, setFavorisSeuls] = useState(false)

  async function charger() {
    setRessources(await api.get('/ressources'))
  }
  useEffect(() => { charger() }, [])

  // Les listes de filtres sont déduites des données elles-mêmes.
  const competences = useMemo(
    () => [...new Set(ressources.map((r) => r.competence))].sort(),
    [ressources]
  )

  const filtrees = ressources.filter((r) =>
    (!competence || r.competence === competence) &&
    (!type || r.type === type) &&
    (!favorisSeuls || r.favori) &&
    (!recherche || r.nom.toLowerCase().includes(recherche.toLowerCase()))
  )

  async function basculerFavori(r) {
    await api.patch(`/ressources/${r.id}`, { favori: !r.favori })
    charger()
  }

  return (
    <>
      <section className="carte">
        <h2>Bibliothèque <span className="muet mono" style={{ fontSize: '1rem' }}>— {filtrees.length} ressources</span></h2>

        {/* Filtres */}
        <div className="rangee" style={{ marginBottom: 12 }}>
          <input
            className="espace" placeholder="Rechercher par nom…"
            value={recherche} onChange={(e) => setRecherche(e.target.value)}
          />
          <select style={{ width: 190 }} value={competence} onChange={(e) => setCompetence(e.target.value)}>
            <option value="">Toutes les compétences</option>
            {competences.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <select style={{ width: 160 }} value={type} onChange={(e) => setType(e.target.value)}>
            <option value="">Tous les types</option>
            {Object.entries(LIBELLE_TYPE).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <button
            className={'petit' + (favorisSeuls ? '' : ' secondaire')}
            onClick={() => setFavorisSeuls((v) => !v)}
          >
            ★ Favoris
          </button>
        </div>

        {/* La table */}
        {filtrees.map((r) => (
          <div className="ress-ligne" key={r.id}>
            <button
              className={'etoile' + (r.favori ? ' actif' : '')}
              title={r.favori ? 'Retirer des favoris' : 'Ajouter aux favoris'}
              onClick={() => basculerFavori(r)}
            >★</button>
            <div>
              {r.lien
                ? <a href={r.lien} target="_blank" rel="noreferrer"><strong>{r.nom}</strong></a>
                : <strong>{r.nom}</strong>}
              {' '}{r.principale && <span className="badge-principale">principale</span>}
            </div>
            <span className="muet col-sup">{LIBELLE_TYPE[r.type]}</span>
            <span className="muet petit-texte col-sup">{r.competence}</span>
            <span className="col-sup">
              {r.gratuit
                ? <span className="petit-texte" style={{ color: 'var(--succes)' }}>gratuit</span>
                : <span className="badge-paye">payant</span>}
            </span>
          </div>
        ))}
        {filtrees.length === 0 && <p className="muet">Aucune ressource ne correspond aux filtres.</p>}
      </section>
    </>
  )
}
