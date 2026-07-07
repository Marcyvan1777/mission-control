// Dimanche.jsx — L'écran du dimanche soir (et du recul sur le plan).
// La Ligne (frise ferroviaire 12 mois), le bilan hebdomadaire avec historique,
// la heatmap d'assiduité, les graphiques d'heures et le suivi des plans.
import React, { useEffect, useState } from 'react'
import { api } from '../api.js'
import { dateCourte, formatHeures } from '../utils.js'

export default function Dimanche({ params, blocs, rafraichir }) {
  const [ligne, setLigne] = useState(null)
  const [bilans, setBilans] = useState([])
  const [heatmap, setHeatmap] = useState(null)
  const [hebdo, setHebdo] = useState([])
  const [parBloc, setParBloc] = useState([])
  const [historique, setHistorique] = useState([])
  const [sessions, setSessions] = useState([])
  const [consommation, setConsommation] = useState(null)

  // Formulaire de bilan
  const [produit, setProduit] = useState('')
  const [creneaux, setCreneaux] = useState('')

  async function charger() {
    const [l, b, hm, hb, pb, hp, ss, sc] = await Promise.all([
      api.get('/ligne'),
      api.get('/bilans'),
      api.get('/stats/heatmap'),
      api.get('/stats/hebdo'),
      api.get('/stats/par-bloc'),
      api.get('/plan/historique?limite=14'),
      api.get('/sessions'),
      api.get('/bilans/signal-consommation'),
    ])
    setLigne(l); setBilans(b); setHeatmap(hm); setHebdo(hb)
    setParBloc(pb); setHistorique(hp); setSessions(ss.slice(0, 20))
    setConsommation(sc.type ? sc : null)
  }
  useEffect(() => { charger() }, [params?.date_depart])

  async function changerDepart(e) {
    await api.patch('/parametres', { date_depart: e.target.value })
    rafraichir()
  }

  async function enregistrerBilan(e) {
    e.preventDefault()
    await api.post('/bilans', { produit, creneaux_profonds: creneaux })
    setProduit(''); setCreneaux('')
    charger()
  }

  return (
    <>
      {consommation && (
        <div className="alerte">
          <div className="titre">🛑 {consommation.message}</div>
          <div className="remede">{consommation.remede}</div>
        </div>
      )}

      {/* La Ligne */}
      <section className="carte">
        <h2>La Ligne — 12 mois</h2>
        <div className="rangee petit-texte">
          <label style={{ margin: 0 }}>Date de départ&nbsp;:</label>
          <input
            type="date" style={{ width: 160 }}
            value={ligne?.date_depart || ''} onChange={changerDepart}
          />
          {ligne && (
            <span className="muet mono">
              locomotive à {formatHeures(ligne.locomotive.mois_ecoules)} mois
            </span>
          )}
        </div>

        {ligne && <Frise ligne={ligne} />}

        {ligne && (
          <div style={{ marginTop: 18 }}>
            {ligne.gares.map((g) => (
              <div className="gare-detail" key={g.code}>
                <span className="code">{g.code}</span> — <strong>{g.titre}</strong>
                {g.atteinte && <span className="badge livre" style={{ marginLeft: 8 }}>atteinte</span>}
                <div className="petit-texte muet">{g.details}</div>
              </div>
            ))}
          </div>
        )}
      </section>

      <div className="grille-2">
        {/* Formulaire de bilan */}
        <section className="carte">
          <h2>Bilan de la semaine</h2>
          <form onSubmit={enregistrerBilan}>
            <label>Qu'ai-je produit cette semaine ?</label>
            <textarea value={produit} onChange={(e) => setProduit(e.target.value)}
              placeholder="Livrables concrets, commits, notebooks…" />
            <label style={{ marginTop: 10 }}>Mes 3 créneaux profonds de la semaine prochaine</label>
            <textarea value={creneaux} onChange={(e) => setCreneaux(e.target.value)}
              placeholder="Jour, heure, sujet…" />
            <button className="signal" type="submit" style={{ marginTop: 10 }}>
              Clôturer la semaine
            </button>
          </form>
        </section>

        {/* Historique des bilans */}
        <section className="carte">
          <h2>Semaines passées</h2>
          {bilans.length === 0 && <p className="muet">Aucun bilan enregistré.</p>}
          {bilans.map((b) => (
            <div className="liste-item" key={b.id} style={{ alignItems: 'flex-start' }}>
              <span className="mono muet">{dateCourte(b.date)}</span>
              <div className="espace">
                <div className="petit-texte">{b.produit || <span className="muet">—</span>}</div>
              </div>
              <span className="mono" title="heures loguées cette semaine">{formatHeures(b.heures_semaine)} h</span>
            </div>
          ))}
        </section>
      </div>

      {/* Assiduité */}
      <section className="carte">
        <h2>Assiduité — 12 derniers mois</h2>
        {heatmap && <Heatmap data={heatmap} />}
        <div className="legende">
          Moins
          <span className="hm-jour" /><span className="hm-jour hm-1" />
          <span className="hm-jour hm-2" /><span className="hm-jour hm-3" />
          <span className="hm-jour hm-4" />
          Plus
        </div>
      </section>

      <div className="grille-2">
        <section className="carte">
          <h2>Heures par semaine</h2>
          <BarresHebdo data={hebdo} />
        </section>

        <section className="carte">
          <h2>Répartition par bloc</h2>
          <Repartition data={parBloc} />
        </section>
      </div>

      {/* Sessions récentes : correction / suppression d'une erreur de saisie */}
      <section className="carte">
        <h2>Sessions récentes</h2>
        {sessions.length === 0 && <p className="muet">Aucune session loguée.</p>}
        {sessions.map((s) => (
          <SessionEditable key={s.id} session={s} blocs={blocs} recharger={() => { charger(); rafraichir() }} />
        ))}
      </section>

      {/* Suivi des plans quotidiens */}
      <section className="carte">
        <h2>Taux de suivi des derniers plans</h2>
        {historique.filter((p) => p.cloture).length === 0 && (
          <p className="muet">Aucune journée clôturée pour l'instant.</p>
        )}
        {historique.filter((p) => p.cloture).map((p) => (
          <div className="liste-item" key={p.id}>
            <span className="mono muet">{dateCourte(p.date)}</span>
            <span className="badge en_file">{p.type_jour}</span>
            <span className="mono muet petit-texte">{p.minutes_disponibles} min</span>
            <span className="espace" />
            <div className="barre" style={{ width: 140 }}>
              <span style={{ width: Math.round((p.taux_suivi || 0) * 100) + '%' }} />
            </div>
            <span className="mono">{p.taux_suivi != null ? Math.round(p.taux_suivi * 100) + ' %' : '—'}</span>
          </div>
        ))}
      </section>
    </>
  )
}

// Une session loguée, corrigeable (durée) ou supprimable en cas d'erreur.
function SessionEditable({ session: s, blocs, recharger }) {
  const [duree, setDuree] = useState(String(s.duree_h))
  const nomBloc = blocs.find((b) => b.id === s.bloc_id)?.nom || '?'

  async function corriger() {
    await api.patch(`/sessions/${s.id}`, { duree_h: Number(duree) })
    recharger()
  }
  async function supprimer() {
    if (!confirm('Supprimer cette session ?')) return
    await api.del(`/sessions/${s.id}`)
    recharger()
  }

  return (
    <div className="liste-item">
      <span className="mono muet">{dateCourte(s.date)}</span>
      <strong>{nomBloc}</strong>
      <span className="espace muet petit-texte">{s.note_production}</span>
      <input
        type="number" min="0.25" step="0.25" style={{ width: 80 }}
        value={duree} onChange={(e) => setDuree(e.target.value)}
      />
      <span className="muet petit-texte">h</span>
      {Number(duree) !== s.duree_h && (
        <button className="petit" onClick={corriger}>OK</button>
      )}
      <button className="danger petit" onClick={supprimer}>✕</button>
    </div>
  )
}

// Frise ferroviaire : voie, progression, gares et locomotive positionnée.
function Frise({ ligne }) {
  return (
    <div className="ligne-cadre">
      <div className="rail-piste">
        <div className="rail-voie" />
        <div className="rail-progres" style={{ width: ligne.locomotive.pourcentage + '%' }} />
        <div className="loco" style={{ left: ligne.locomotive.pourcentage + '%' }}>🚂</div>
        {ligne.gares.map((g) => (
          <div
            key={g.code}
            className={'gare' + (g.atteinte ? ' atteinte' : '')}
            style={{ left: g.pourcentage + '%' }}
          >
            <div className="code">{g.code}</div>
            <div className="gare-titre">{g.titre}</div>
            <div className="point" />
          </div>
        ))}
      </div>
    </div>
  )
}

// Choisit la classe d'intensité selon les heures d'un jour.
function niveau(h) {
  if (h <= 0) return ''
  if (h < 1) return 'hm-1'
  if (h < 2) return 'hm-2'
  if (h < 4) return 'hm-3'
  return 'hm-4'
}

function Heatmap({ data }) {
  // On reconstruit un calendrier complet aligné sur le lundi, jour par jour.
  const parJour = new Map(data.jours.map((j) => [j.date, j.heures]))
  const fin = new Date(data.fin + 'T00:00:00')
  let debut = new Date(data.debut + 'T00:00:00')
  const offset = (debut.getDay() + 6) % 7
  debut.setDate(debut.getDate() - offset)

  const cases = []
  for (let d = new Date(debut); d <= fin; d.setDate(d.getDate() + 1)) {
    const iso = d.toISOString().slice(0, 10)
    const h = parJour.get(iso) || 0
    cases.push(
      <span
        key={iso}
        className={'hm-jour ' + niveau(h)}
        title={`${dateCourte(iso)} — ${formatHeures(h)} h`}
      />
    )
  }
  return <div className="heatmap">{cases}</div>
}

function BarresHebdo({ data }) {
  const max = Math.max(1, ...data.map((s) => s.heures))
  return (
    <div className="barres">
      {data.map((s) => (
        <div className="colonne" key={s.semaine_du}>
          <div className="etiq">{formatHeures(s.heures)}</div>
          <div className="tige" style={{ height: (100 * s.heures / max) + '%' }} />
          <div className="etiq">{dateCourte(s.semaine_du)}</div>
        </div>
      ))}
    </div>
  )
}

function Repartition({ data }) {
  if (data.length === 0) return <p className="muet">Aucune heure loguée pour l'instant.</p>
  const max = Math.max(...data.map((d) => d.heures))
  return (
    <div>
      {data.map((d) => (
        <div className="repart-ligne" key={d.bloc}>
          <span className="petit-texte">{d.bloc}</span>
          <div className="barre"><span style={{ width: (100 * d.heures / max) + '%' }} /></div>
          <span className="mono petit-texte">{formatHeures(d.heures)} h</span>
        </div>
      ))}
    </div>
  )
}
