// Tests.jsx — Les tests de vérité.
// En attente (les échus mis en évidence) triés par échéance, boutons
// Réussi / Échoué, et historique. Le ton rappelle que l'échec est une
// information, pas une faute.
import React, { useEffect, useState } from 'react'
import { api } from '../api.js'
import { dateCourte } from '../utils.js'

const LIBELLE_TYPE = {
  oral_3min: 'Explication orale · 3 minutes',
  reconstruction: 'Reconstruction de mémoire',
}

export default function Tests({ rafraichir }) {
  const [tests, setTests] = useState([])

  async function charger() {
    setTests(await api.get('/tests'))
  }
  useEffect(() => { charger() }, [])

  async function marquer(id, reussi) {
    await api.post(`/tests/${id}/${reussi ? 'reussi' : 'echoue'}`)
    await charger()
    rafraichir()
  }

  const enAttente = tests.filter((t) => t.statut === 'en_attente')
  const historique = tests.filter((t) => t.statut !== 'en_attente')

  return (
    <>
      <div className="alerte info">
        <div className="titre">Pourquoi ces tests ?</div>
        <div className="petit-texte">
          À chaque livraison, deux tests se programment : une explication orale à J+2 et une
          reconstruction de mémoire à J+7. Ils détectent le « j'avance trop vite sans apprendre ».
          Un échec n'est pas une faute : c'est une information, et il reprogramme simplement une reprise à J+7.
        </div>
      </div>

      <section className="carte">
        <h2>En attente</h2>
        {enAttente.length === 0 && <p className="muet">Aucun test en attente. Livrez un bloc pour en programmer.</p>}
        {enAttente.map((t) => (
          <div key={t.id} className={'liste-item' + (t.echu ? ' echu' : '')}>
            <div className="espace">
              <strong>{LIBELLE_TYPE[t.type]}</strong>
              <div className="petit-texte muet">
                {t.bloc_nom} · échéance <span className="mono">{dateCourte(t.date_echeance)}</span>
                {t.origine === 'reprise après échec' && ' · reprise'}
              </div>
            </div>
            {t.echu && <span className="pastille-echu">ÉCHU</span>}
            <button className="succes petit" onClick={() => marquer(t.id, true)}>Réussi</button>
            <button className="danger petit" onClick={() => marquer(t.id, false)}>Échoué</button>
          </div>
        ))}
      </section>

      <section className="carte">
        <h2>Historique</h2>
        {historique.length === 0 && <p className="muet">Rien encore.</p>}
        {historique.map((t) => (
          <div key={t.id} className="liste-item">
            <span className={'badge ' + (t.statut === 'reussi' ? 'livre' : 'en_pause')}>
              {t.statut === 'reussi' ? 'réussi' : 'échoué'}
            </span>
            <strong>{LIBELLE_TYPE[t.type]}</strong>
            <span className="muet petit-texte">{t.bloc_nom}</span>
            <span className="espace" />
            <span className="mono muet petit-texte">{dateCourte(t.date_echeance)}</span>
          </div>
        ))}
      </section>
    </>
  )
}
