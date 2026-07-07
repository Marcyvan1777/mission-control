// Parametres.jsx — Réglages : temps disponibles par défaut, Mode Examens,
// statut du coach IA (clé Mistral), export / import JSON et réinitialisation.
import React, { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { dateFrancaise } from '../utils.js'

export default function Parametres({ params, rafraichir }) {
  const [message, setMessage] = useState(null)
  const [coachActif, setCoachActif] = useState(false)
  const [minSemaine, setMinSemaine] = useState('')
  const [minWeekend, setMinWeekend] = useState('')
  const fichierRef = useRef(null)

  useEffect(() => {
    api.get('/coach/statut').then((s) => setCoachActif(s.actif)).catch(() => {})
  }, [])
  useEffect(() => {
    if (params) {
      setMinSemaine(String(params.minutes_semaine))
      setMinWeekend(String(params.minutes_weekend))
    }
  }, [params?.minutes_semaine, params?.minutes_weekend])

  async function enregistrerTemps() {
    await api.patch('/parametres', {
      minutes_semaine: Number(minSemaine),
      minutes_weekend: Number(minWeekend),
    })
    setMessage('Temps par défaut enregistrés. Le prochain plan les utilisera.')
    rafraichir()
  }

  async function basculerExamens() {
    await api.patch('/parametres', { mode_examens: !params.mode_examens })
    rafraichir()
  }

  // Export : on récupère le JSON complet et on déclenche un téléchargement.
  async function exporter() {
    const donnees = await api.get('/parametres/export')
    const blob = new Blob([JSON.stringify(donnees, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `mission-control-${new Date().toISOString().slice(0, 10)}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  // Import : on lit le fichier choisi et on l'envoie au backend.
  async function importer(e) {
    const fichier = e.target.files[0]
    if (!fichier) return
    if (!confirm('Importer remplacera TOUTES les données actuelles. Continuer ?')) return
    const texte = await fichier.text()
    try {
      await api.post('/parametres/import', JSON.parse(texte))
      setMessage('Import réussi.')
      rafraichir()
    } catch (err) {
      setMessage('Échec de l\'import : ' + err.message)
    }
    e.target.value = ''
  }

  async function reinitialiser() {
    if (!confirm('Réinitialiser efface TOUT (sessions, plans, streaks, bilans) et remet le curriculum à zéro. Exportez d\'abord ! Continuer ?')) return
    if (!confirm('Vraiment sûr ? Cette action est irréversible.')) return
    await api.post('/parametres/reinitialiser')
    setMessage('Application réinitialisée.')
    rafraichir()
  }

  if (!params) return null

  return (
    <>
      {message && <div className="alerte info"><div className="titre">{message}</div></div>}

      <section className="carte">
        <h2>Temps disponible par défaut</h2>
        <p className="petit-texte muet">
          Le moteur compose le plan du jour avec ce budget (surchargable chaque
          matin via « aujourd'hui j'ai X minutes »).
        </p>
        <div className="rangee" style={{ alignItems: 'flex-end' }}>
          <div style={{ width: 160 }}>
            <label>Semaine (minutes)</label>
            <input type="number" min="0" step="5" value={minSemaine}
              onChange={(e) => setMinSemaine(e.target.value)} />
          </div>
          <div style={{ width: 160 }}>
            <label>Week-end (minutes)</label>
            <input type="number" min="0" step="5" value={minWeekend}
              onChange={(e) => setMinWeekend(e.target.value)} />
          </div>
          <button onClick={enregistrerTemps}>Enregistrer</button>
        </div>
      </section>

      <section className="carte">
        <h2>Mode Examens</h2>
        <p className="petit-texte muet">
          Pause officielle : le plan se réduit à « katas 15 min seulement », aucune
          culpabilisation sur les heures, bannière « priorité au master ». La
          période est enregistrée.
        </p>
        <div className="rangee">
          <button className={params.mode_examens ? 'signal' : ''} onClick={basculerExamens}>
            {params.mode_examens ? 'Désactiver le mode examens' : 'Activer le mode examens'}
          </button>
          {params.mode_examens && params.examens_debut && (
            <span className="petit-texte muet">Actif depuis le {dateFrancaise(params.examens_debut)}</span>
          )}
          {!params.mode_examens && params.examens_fin && (
            <span className="petit-texte muet">Dernière pause terminée le {dateFrancaise(params.examens_fin)}</span>
          )}
        </div>
      </section>

      <section className="carte">
        <h2>Coach IA (optionnel)</h2>
        <div className="rangee">
          <span className={'badge ' + (coachActif ? 'livre' : 'en_file')}>
            {coachActif ? 'actif — clé Mistral détectée' : 'inactif — pas de clé'}
          </span>
        </div>
        <p className="petit-texte muet" style={{ marginTop: 8 }}>
          Le coach reformule le plan en message de motivation et comprend « je n'ai
          que 45 minutes » en langage libre. Il ne décide jamais des priorités :
          c'est toujours le moteur de règles qui compose le plan. Pour l'activer,
          définissez la variable d'environnement <code className="mono">MISTRAL_API_KEY</code> avant
          de lancer le backend, puis redémarrez. Sans clé, tout fonctionne — sans messages.
        </p>
      </section>

      <section className="carte">
        <h2>Sauvegarde des données</h2>
        <p className="petit-texte muet">
          Exportez régulièrement pour ne jamais perdre votre historique. L'import
          réinjecte un fichier exporté et remplace les données existantes.
        </p>
        <div className="rangee">
          <button onClick={exporter}>Exporter en JSON</button>
          <button className="secondaire" onClick={() => fichierRef.current.click()}>Importer un JSON</button>
          <input ref={fichierRef} type="file" accept="application/json"
            style={{ display: 'none' }} onChange={importer} />
        </div>
      </section>

      <section className="carte">
        <h2>Zone dangereuse</h2>
        <p className="petit-texte muet">
          Réinitialiser remet l'application dans son état d'origine : curriculum
          complet, zéro heure, zéro streak.
        </p>
        <button className="danger" onClick={reinitialiser}>Réinitialiser l'application</button>
      </section>
    </>
  )
}
