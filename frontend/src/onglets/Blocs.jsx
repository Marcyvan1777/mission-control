// Blocs.jsx — Gestion des 16 blocs de compétence.
// Tri par statut, barre de progression, boutons Démarrer/Pause/Livrer (la règle
// de la série désactive Démarrer si un bloc est déjà en cours), alerte de
// dépassement, carnet d'architecture (notes markdown), édition et bloc perso.
import React, { useEffect, useState } from 'react'
import { api } from '../api.js'
import { formatHeures } from '../utils.js'

// Ordre d'affichage des statuts.
const ORDRE_STATUT = { en_cours: 0, en_file: 1, en_pause: 2, livre: 3, en_continu: 4 }
const LIBELLE_STATUT = {
  en_cours: 'en cours', en_file: 'en file', en_pause: 'en pause',
  livre: 'livré', en_continu: 'en continu',
}

export default function Blocs({ blocs, rafraichir }) {
  const [message, setMessage] = useState(null) // pour afficher l'erreur de la règle de la série
  const unBlocEnCours = blocs.some((b) => b.statut === 'en_cours')

  const tries = [...blocs].sort(
    (a, b) => (ORDRE_STATUT[a.statut] - ORDRE_STATUT[b.statut]) || (a.ordre - b.ordre)
  )

  async function action(chemin) {
    setMessage(null)
    try {
      await api.post(chemin)
      rafraichir()
    } catch (e) {
      // 409 = règle de la série violée : on affiche le message métier.
      setMessage(e.message)
    }
  }

  return (
    <>
      {message && (
        <div className="alerte">
          <div className="titre">Règle de la série</div>
          <div className="petit-texte">{message}</div>
        </div>
      )}

      <NouveauBloc rafraichir={rafraichir} />

      {tries.map((b) => (
        <FicheBloc
          key={b.id}
          bloc={b}
          unBlocEnCours={unBlocEnCours}
          action={action}
          rafraichir={rafraichir}
        />
      ))}
    </>
  )
}

function FicheBloc({ bloc, unBlocEnCours, action, rafraichir }) {
  const [ouvertNotes, setOuvertNotes] = useState(false)
  const [ouvertEtapes, setOuvertEtapes] = useState(false)
  const [edition, setEdition] = useState(false)

  const budget = bloc.budget_max
  const pct = budget ? Math.min(100, (bloc.heures_cumulees / budget) * 100) : 0
  const depasse = bloc.alerte_depassement != null
  // Démarrer est bloqué si un autre bloc est déjà en cours (sauf pour ce bloc lui-même).
  const demarrerBloque = unBlocEnCours && bloc.statut !== 'en_cours'

  return (
    <section className="carte">
      <div className="rangee">
        <h3 style={{ margin: 0 }}>{bloc.nom}</h3>
        <span className={'badge ' + bloc.statut}>{LIBELLE_STATUT[bloc.statut]}</span>
        <span className="espace" />
        <span className="mono muet petit-texte">
          {formatHeures(bloc.heures_cumulees)} / {budget ? formatHeures(budget) : '—'} h
        </span>
      </div>

      <p className="petit-texte muet" style={{ margin: '6px 0' }}>
        🎯 {bloc.livrable} · 📚 {bloc.ressource}
      </p>

      {budget && (
        <div className={'barre' + (depasse ? ' depasse' : '')}>
          <span style={{ width: pct + '%' }} />
        </div>
      )}

      {depasse && (
        <div className="alerte" style={{ marginTop: 10 }}>
          <div className="titre">🐢 {bloc.alerte_depassement.message}</div>
          <div className="remede">{bloc.alerte_depassement.remede}</div>
        </div>
      )}

      <div className="rangee" style={{ marginTop: 12 }}>
        {bloc.statut !== 'en_continu' && (
          <>
            {bloc.statut !== 'en_cours' ? (
              <span title={demarrerBloque
                ? "Règle de la série : un seul bloc dominant à la fois. Livrez ou mettez en pause le bloc en cours."
                : "Démarrer ce bloc"}>
                <button disabled={demarrerBloque} onClick={() => action(`/blocs/${bloc.id}/demarrer`)}>
                  Démarrer
                </button>
              </span>
            ) : (
              <button className="secondaire" onClick={() => action(`/blocs/${bloc.id}/pause`)}>
                Mettre en pause
              </button>
            )}
            {bloc.statut !== 'livre' && (
              <button className="succes" onClick={() => action(`/blocs/${bloc.id}/livrer`)}>
                Livrable publié
              </button>
            )}
          </>
        )}
        <span className="espace" />
        <button className="secondaire petit" onClick={() => setOuvertEtapes((v) => !v)}>
          {ouvertEtapes ? 'Masquer les étapes' : 'Étapes du curriculum'}
        </button>
        <button className="secondaire petit" onClick={() => setOuvertNotes((v) => !v)}>
          Carnet d'architecture
        </button>
        <button className="secondaire petit" onClick={() => setEdition((v) => !v)}>
          Modifier
        </button>
      </div>

      {ouvertEtapes && <EtapesDuBloc bloc={bloc} />}
      {ouvertNotes && <Carnet bloc={bloc} rafraichir={rafraichir} />}
      {edition && <EditionBloc bloc={bloc} rafraichir={rafraichir} fermer={() => setEdition(false)} />}
    </section>
  )
}

// Les étapes du curriculum d'un bloc : état, progression en minutes, ressources,
// clôture manuelle, et ajout d'une étape personnalisée.
function EtapesDuBloc({ bloc }) {
  const [etapes, setEtapes] = useState(null)
  const [titre, setTitre] = useState('')
  const [duree, setDuree] = useState('')

  async function charger() {
    setEtapes(await api.get(`/blocs/${bloc.id}/etapes`))
  }
  useEffect(() => { charger() }, [bloc.id])

  async function terminer(e) {
    await api.patch(`/etapes/${e.id}`, { statut: 'terminee' })
    charger()
  }

  async function ajouter(ev) {
    ev.preventDefault()
    await api.post(`/blocs/${bloc.id}/etapes`, { titre, duree_estimee_h: Number(duree) })
    setTitre(''); setDuree('')
    charger()
  }

  if (etapes === null) return <p className="muet petit-texte">Chargement…</p>
  if (etapes.length === 0) {
    return <p className="muet petit-texte" style={{ marginTop: 10 }}>
      Pas d'étapes fixes : les tâches de ce bloc sont créées automatiquement à
      chaque livraison (règle Communication).
    </p>
  }

  return (
    <div style={{ marginTop: 12 }}>
      {etapes.map((e) => {
        const totalMin = Math.round(e.duree_estimee_h * 60)
        const pct = totalMin ? Math.min(100, (e.minutes_faites / totalMin) * 100) : 0
        return (
          <div className={'etape-ligne' + (e.statut === 'terminee' ? ' terminee' : '')} key={e.id}>
            <span className="ordre">{e.ordre}.</span>
            <div>
              <span className="titre-etape">{e.titre}</span>
              {e.statut === 'en_cours' && <span className="badge en_cours" style={{ marginLeft: 6 }}>en cours</span>}
              <div>
                {e.ressources.map((r) =>
                  r.lien
                    ? <a key={r.id} className="ressource-lien" href={r.lien} target="_blank" rel="noreferrer">{r.nom} ↗</a>
                    : <span key={r.id} className="ressource-sans-lien">{r.nom}</span>
                )}
              </div>
            </div>
            <div className="duree-col">
              <div className="barre"><span style={{ width: pct + '%' }} /></div>
              <div className="petit-texte muet mono">
                {e.minutes_faites}/{totalMin} min
              </div>
            </div>
            <div className="action-col">
              {e.statut !== 'terminee' && (
                <button className="secondaire petit" onClick={() => terminer(e)}>Terminer</button>
              )}
            </div>
          </div>
        )
      })}

      <form onSubmit={ajouter} className="rangee" style={{ marginTop: 10, alignItems: 'flex-end' }}>
        <div className="espace">
          <label>Nouvelle étape</label>
          <input value={titre} onChange={(e) => setTitre(e.target.value)} placeholder="Titre" required />
        </div>
        <div style={{ width: 110 }}>
          <label>Durée (h)</label>
          <input type="number" min="0.5" step="0.5" value={duree} onChange={(e) => setDuree(e.target.value)} required />
        </div>
        <button type="submit" className="petit">Ajouter</button>
      </form>
    </div>
  )
}

// Carnet d'architecture : notes markdown libres ("les 5 décisions clés et pourquoi").
function Carnet({ bloc, rafraichir }) {
  const [texte, setTexte] = useState(bloc.notes_md || '')
  const [sauve, setSauve] = useState(false)

  async function enregistrer() {
    await api.patch(`/blocs/${bloc.id}`, { notes_md: texte })
    setSauve(true)
    setTimeout(() => setSauve(false), 1500)
    rafraichir()
  }

  return (
    <div style={{ marginTop: 12 }}>
      <label>Décisions clés et pourquoi (markdown libre)</label>
      <textarea value={texte} onChange={(e) => setTexte(e.target.value)} style={{ minHeight: 120 }} />
      <div className="rangee" style={{ marginTop: 6 }}>
        <button className="petit" onClick={enregistrer}>Enregistrer les notes</button>
        {sauve && <span className="petit-texte" style={{ color: 'var(--succes)' }}>Enregistré ✓</span>}
      </div>
    </div>
  )
}

// Édition du budget d'un bloc (+ suppression si personnalisé).
function EditionBloc({ bloc, rafraichir, fermer }) {
  const [bmin, setBmin] = useState(bloc.budget_min ?? '')
  const [bmax, setBmax] = useState(bloc.budget_max ?? '')

  async function enregistrer() {
    await api.patch(`/blocs/${bloc.id}`, {
      budget_min: bmin === '' ? null : Number(bmin),
      budget_max: bmax === '' ? null : Number(bmax),
    })
    fermer()
    rafraichir()
  }

  async function supprimer() {
    if (!confirm(`Supprimer le bloc « ${bloc.nom} » ?`)) return
    try {
      await api.del(`/blocs/${bloc.id}`)
      rafraichir()
    } catch (e) {
      alert(e.message)
    }
  }

  return (
    <div style={{ marginTop: 12 }} className="rangee">
      <div style={{ width: 120 }}>
        <label>Budget min (h)</label>
        <input type="number" value={bmin} onChange={(e) => setBmin(e.target.value)} />
      </div>
      <div style={{ width: 120 }}>
        <label>Budget max (h)</label>
        <input type="number" value={bmax} onChange={(e) => setBmax(e.target.value)} />
      </div>
      <span className="espace" />
      <button className="petit" onClick={enregistrer}>Enregistrer</button>
      {bloc.personnalise && <button className="danger petit" onClick={supprimer}>Supprimer</button>}
    </div>
  )
}

// Ajout d'un bloc personnalisé.
function NouveauBloc({ rafraichir }) {
  const [ouvert, setOuvert] = useState(false)
  const [nom, setNom] = useState('')
  const [bmax, setBmax] = useState('')
  const [livrable, setLivrable] = useState('')

  async function creer(e) {
    e.preventDefault()
    await api.post('/blocs', {
      nom,
      budget_max: bmax === '' ? null : Number(bmax),
      livrable,
    })
    setNom(''); setBmax(''); setLivrable(''); setOuvert(false)
    rafraichir()
  }

  if (!ouvert) {
    return (
      <div style={{ marginBottom: 18 }}>
        <button className="secondaire" onClick={() => setOuvert(true)}>+ Ajouter un bloc personnalisé</button>
      </div>
    )
  }

  return (
    <section className="carte">
      <h3>Nouveau bloc personnalisé</h3>
      <form onSubmit={creer} className="rangee" style={{ alignItems: 'flex-end' }}>
        <div className="espace">
          <label>Nom</label>
          <input value={nom} onChange={(e) => setNom(e.target.value)} required />
        </div>
        <div style={{ width: 120 }}>
          <label>Budget max (h)</label>
          <input type="number" value={bmax} onChange={(e) => setBmax(e.target.value)} />
        </div>
        <div className="espace">
          <label>Livrable attendu</label>
          <input value={livrable} onChange={(e) => setLivrable(e.target.value)} />
        </div>
        <button type="submit">Créer</button>
        <button type="button" className="secondaire" onClick={() => setOuvert(false)}>Annuler</button>
      </form>
    </section>
  )
}
