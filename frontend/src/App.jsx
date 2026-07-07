// App.jsx — Composant racine : en-tête permanent + navigation par onglets.
//
// V3 : l'écran d'accueil est le PLAN DU JOUR (la boucle d'usage quotidienne).
// App détient les données transversales (blocs, routines, paramètres) et une
// fonction `rafraichir` que les onglets appellent après chaque action pour que
// l'en-tête (bloc dominant, streaks) reste synchronisé.
import React, { useEffect, useState, useCallback } from 'react'
import { api } from './api.js'
import { dateFrancaise } from './utils.js'

import PlanDuJour from './onglets/PlanDuJour.jsx'
import Blocs from './onglets/Blocs.jsx'
import Bibliotheque from './onglets/Bibliotheque.jsx'
import Tests from './onglets/Tests.jsx'
import Dimanche from './onglets/Dimanche.jsx'
import Parametres from './onglets/Parametres.jsx'

const ONGLETS = [
  { cle: 'plan', nom: 'Plan du jour' },
  { cle: 'blocs', nom: 'Blocs' },
  { cle: 'bibliotheque', nom: 'Bibliothèque' },
  { cle: 'tests', nom: 'Tests de vérité' },
  { cle: 'dimanche', nom: 'Dimanche soir' },
  { cle: 'parametres', nom: 'Paramètres' },
]

export default function App() {
  const [onglet, setOnglet] = useState('plan')
  const [blocs, setBlocs] = useState([])
  const [routines, setRoutines] = useState([])
  const [params, setParams] = useState(null)

  // Charge les données transversales. useCallback pour la passer aux enfants.
  const rafraichir = useCallback(async () => {
    const [b, r, p] = await Promise.all([
      api.get('/blocs'),
      api.get('/routines'),
      api.get('/parametres'),
    ])
    setBlocs(b)
    setRoutines(r)
    setParams(p)
  }, [])

  useEffect(() => { rafraichir() }, [rafraichir])

  const dominant = blocs.find((b) => b.statut === 'en_cours')
  const katas = routines.find((r) => r.cle === 'katas')
  const sql = routines.find((r) => r.cle === 'sql')

  const contexteCommun = { blocs, routines, params, rafraichir, allerA: setOnglet }

  return (
    <>
      {params?.mode_examens && (
        <div className="bandeau-examens">
          🎓 Mode Examens actif — priorité au master. Objectif réduit, aucune culpabilisation sur les heures.
        </div>
      )}

      {/* En-tête permanent façon tableau des départs de gare */}
      <header className="entete">
        <div className="entete-haut">
          <span className="entete-titre">🚂 Mission Control</span>
          <span className="espace" />
          <span className="entete-date mono">{dateFrancaise(new Date())}</span>
        </div>

        <div className="departs">
          <Depart etiquette="Bloc dominant">
            {dominant ? (
              <span className="valeur rail">
                {dominant.nom}{' '}
                <span className="muet petit-texte">
                  {formatH(dominant.heures_cumulees)}/{dominant.budget_max ? formatH(dominant.budget_max) : '—'} h
                </span>
              </span>
            ) : (
              <span className="valeur muet">aucun — démarrez un bloc</span>
            )}
          </Depart>
          <Depart etiquette="Streak katas">
            <span className="valeur orange">{katas ? katas.streak : 0} 🔥</span>
          </Depart>
          <Depart etiquette="Streak SQL">
            <span className="valeur orange">{sql ? sql.streak : 0} 🔥</span>
          </Depart>
        </div>

        <nav className="onglets">
          {ONGLETS.map((o) => (
            <button
              key={o.cle}
              className={'onglet' + (onglet === o.cle ? ' actif' : '')}
              onClick={() => setOnglet(o.cle)}
            >
              {o.nom}
            </button>
          ))}
        </nav>
      </header>

      <main className="app">
        {onglet === 'plan' && <PlanDuJour {...contexteCommun} />}
        {onglet === 'blocs' && <Blocs {...contexteCommun} />}
        {onglet === 'bibliotheque' && <Bibliotheque {...contexteCommun} />}
        {onglet === 'tests' && <Tests {...contexteCommun} />}
        {onglet === 'dimanche' && <Dimanche {...contexteCommun} />}
        {onglet === 'parametres' && <Parametres {...contexteCommun} />}
      </main>
    </>
  )
}

function Depart({ etiquette, children }) {
  return (
    <div className="depart">
      <div className="etiquette">{etiquette}</div>
      <div>{children}</div>
    </div>
  )
}

function formatH(x) {
  if (x == null) return '—'
  return Number(x).toLocaleString('fr-FR')
}
