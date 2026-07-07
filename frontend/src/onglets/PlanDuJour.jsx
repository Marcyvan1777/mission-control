// PlanDuJour.jsx — L'ÉCRAN DU MATIN (et du soir) : le cœur de la boucle d'usage.
//
// Le matin : le plan généré par le moteur, tâche par tâche, avec les ressources
// exactes à utiliser ; le message du coach (si activé) ; le champ « aujourd'hui
// j'ai X minutes » et l'ajustement en langage naturel.
// Le soir : le panneau de validation (fait / partiel / non fait + minutes + note)
// et le bouton « Clôturer ma journée » qui enregistre tout et prépare demain.
import React, { useEffect, useState } from 'react'
import { api } from '../api.js'
import { dateFrancaise, formatHeures } from '../utils.js'

const LIBELLE_TYPE = {
  routine: 'Routine', test: 'Test de vérité', etape: 'Progression',
  communication: 'Communication', bilan: 'Bilan', info: 'Info',
}
const LIBELLE_JOUR = { semaine: 'Jour de semaine', weekend: 'Week-end', examens: 'Mode examens' }

export default function PlanDuJour({ rafraichir, allerA, blocs = [] }) {
  const [plan, setPlan] = useState(null)
  // Message du coach : chargé À LA DEMANDE seulement (pas d'appel LLM automatique
  // au chargement de l'écran, pour ne pas gaspiller de tokens).
  // tente = l'utilisateur a cliqué au moins une fois.
  const [coach, setCoach] = useState({ actif: false, message: null, chargement: false, tente: false })

  async function chargerMessageCoach() {
    setCoach((c) => ({ ...c, chargement: true, tente: true }))
    try {
      const data = await api.get('/coach/message')
      setCoach({ ...data, chargement: false, tente: true })
    } catch {
      setCoach({ actif: false, message: null, chargement: false, tente: true })
    }
  }
  const [minutes, setMinutes] = useState('')
  const [texteLibre, setTexteLibre] = useState('')
  const [erreur, setErreur] = useState(null)
  const [modeSoir, setModeSoir] = useState(false)
  // validations : { [tache_id]: { statut, minutes_reelles, note } }
  const [validations, setValidations] = useState({})
  // exercices générés par l'IA, par tâche de routine : { [tache_id]: {chargement, data} }
  const [exercices, setExercices] = useState({})
  // exercice déplié (affiché) ou replié, par tâche : { [tache_id]: bool }
  const [exercicesOuverts, setExercicesOuverts] = useState({})
  // ma réponse saisie par tâche : { [tache_id]: "..." }
  const [reponses, setReponses] = useState({})
  // correction de l'IA par tâche : { [tache_id]: {chargement, data, erreur} }
  const [evaluations, setEvaluations] = useState({})

  async function genererExercice(tache) {
    setExercices((e) => ({ ...e, [tache.id]: { chargement: true } }))
    // Nouvel exercice = on repart d'une réponse et d'une correction vierges.
    setReponses((r) => ({ ...r, [tache.id]: '' }))
    setEvaluations((v) => ({ ...v, [tache.id]: undefined }))
    try {
      const data = await api.get(`/coach/exercice/${tache.ref_cle}`)
      setExercices((e) => ({ ...e, [tache.id]: { chargement: false, data } }))
      setExercicesOuverts((o) => ({ ...o, [tache.id]: true })) // déplié après génération
    } catch (err) {
      setExercices((e) => ({ ...e, [tache.id]: { chargement: false, erreur: err.message } }))
    }
  }

  async function evaluerReponse(tache) {
    const ex = exercices[tache.id]?.data
    const reponse = reponses[tache.id] || ''
    if (!ex || !reponse.trim()) return
    setEvaluations((v) => ({ ...v, [tache.id]: { chargement: true } }))
    try {
      const data = await api.post('/coach/exercice/evaluer', {
        competence: ex.competence, exercice: ex.exercice, reponse,
      })
      setEvaluations((v) => ({ ...v, [tache.id]: { chargement: false, data } }))
    } catch (err) {
      setEvaluations((v) => ({ ...v, [tache.id]: { chargement: false, erreur: err.message } }))
    }
  }

  async function charger() {
    const p = await api.get('/plan/aujourdhui')
    setPlan(p)
    // Le message du coach n'est PLUS chargé automatiquement (économie de tokens) :
    // il se demande via le bouton « Un mot du coach ».
    // Recharge l'exercice DÉJÀ fixé du jour pour chaque routine (generer=false :
    // on n'en crée pas de nouveau), pour qu'il persiste au changement d'onglet.
    for (const t of p.taches.filter((t) => t.type === 'routine' && t.ref_cle)) {
      api.get(`/coach/exercice/${t.ref_cle}?generer=false`)
        .then((data) => {
          if (data.existe) setExercices((e) => ({ ...e, [t.id]: { chargement: false, data } }))
        })
        .catch(() => {})
    }
  }
  useEffect(() => { charger() }, [])

  async function regenerer(override) {
    setErreur(null)
    try {
      const corps = override ? { minutes_override: Number(override) } : {}
      setPlan(await api.post('/plan/generer', corps))
      setValidations({})
      setMinutes('')
    } catch (e) { setErreur(e.message) }
  }

  async function ajusterEnLangageNaturel(e) {
    e.preventDefault()
    if (!texteLibre.trim()) return
    setErreur(null)
    try {
      setPlan(await api.post('/coach/ajuster', { texte: texteLibre }))
      setTexteLibre('')
      setValidations({})
    } catch (e2) { setErreur(e2.message) }
  }

  function majValidation(tacheId, champ, valeur) {
    setValidations((v) => ({
      ...v,
      [tacheId]: { statut: null, minutes_reelles: '', note: '', ...v[tacheId], [champ]: valeur },
    }))
  }

  function choisirStatut(tache, statut) {
    // Confort : choisir « fait » préremplit les minutes prévues (si vides).
    setValidations((v) => {
      const courant = v[tache.id] || {}
      return {
        ...v,
        [tache.id]: {
          note: courant.note ?? '',
          minutes_reelles:
            statut === 'fait' && !courant.minutes_reelles
              ? String(tache.duree_min)
              : (courant.minutes_reelles ?? ''),
          statut,
        },
      }
    })
  }

  // Envoie la clôture puis rafraîchit l'en-tête et les jauges des blocs.
  async function envoyerCloture(validations) {
    setErreur(null)
    try {
      setPlan(await api.post('/plan/cloturer', { validations }))
      setModeSoir(false)
      rafraichir() // met à jour streaks, heures et jauges des blocs dans l'en-tête
    } catch (e) { setErreur(e.message) }
  }

  // Chemin AUTOMATIQUE : « j'ai suivi mon plan » = tout fait avec les minutes
  // prévues. Un clic, et les minutes remontent aux étapes et aux jauges des blocs.
  async function cloturerToutFait() {
    const aValider = (plan?.taches || []).filter((t) => t.type !== 'info')
    if (!confirm('Valider tout le plan comme « fait » (minutes prévues) et clôturer la journée ?')) return
    await envoyerCloture(
      aValider.map((t) => ({
        tache_id: t.id, statut: 'fait', minutes_reelles: t.duree_min, note: '',
      }))
    )
  }

  // Chemin DÉTAILLÉ : chaque tâche validée à la main (fait / partiel / non fait).
  async function cloturer() {
    const aValider = (plan?.taches || []).filter((t) => t.type !== 'info')
    const nonRenseignees = aValider.filter((t) => !validations[t.id]?.statut)
    if (nonRenseignees.length > 0 &&
        !confirm(`${nonRenseignees.length} tâche(s) sans validation seront comptées « non faites ». Clôturer quand même ?`)) {
      return
    }
    await envoyerCloture(
      aValider
        .filter((t) => validations[t.id]?.statut)
        .map((t) => ({
          tache_id: t.id,
          statut: validations[t.id].statut,
          minutes_reelles: Number(validations[t.id].minutes_reelles) || 0,
          note: validations[t.id].note || '',
        }))
    )
  }

  if (!plan) return <p className="muet">Génération du plan…</p>

  const tachesActives = plan.taches.filter((t) => t.type !== 'info')
  const infos = plan.taches.filter((t) => t.type === 'info')
  const totalMin = tachesActives.reduce((s, t) => s + t.duree_min, 0)

  return (
    <>
      {/* En-tête du plan */}
      <div className="plan-entete" style={{ marginBottom: 12 }}>
        <h2 style={{ margin: 0 }}>Plan du jour</h2>
        <span className={'type-jour' + (plan.type_jour === 'examens' ? ' examens' : '')}>
          {LIBELLE_JOUR[plan.type_jour]}
        </span>
        <span className="muet mono petit-texte">
          {plan.minutes_disponibles} min disponibles · {totalMin} min planifiées
        </span>
      </div>

      {erreur && (
        <div className="alerte"><div className="titre">{erreur}</div></div>
      )}

      {/* Message du coach : À LA DEMANDE seulement (aucun appel LLM automatique).
          Tant qu'on n'a rien demandé, on n'affiche qu'un petit bouton discret. */}
      {!plan.cloture && !coach.message && (
        <button
          className="secondaire petit"
          style={{ marginBottom: 12 }}
          disabled={coach.chargement}
          onClick={chargerMessageCoach}
        >
          {coach.chargement ? 'Un instant…' : '🚂 Un mot du coach'}
        </button>
      )}
      {coach.message && (
        <div className="coach-carte">
          <div className="qui">🚂 Votre coach</div>
          {coach.message}
        </div>
      )}
      {coach.tente && !coach.chargement && !coach.actif && (
        <span className="petit-texte muet" style={{ marginLeft: 8 }}>
          Coach IA inactif (ajoutez une clé Mistral dans .env).
        </span>
      )}

      {/* Journée clôturée : le récapitulatif remplace les contrôles */}
      {plan.cloture && (() => {
        // Minutes réellement loguées aujourd'hui + heures créditées au bloc dominant.
        const minutesLoguees = plan.taches.reduce((s, t) => s + (t.minutes_reelles || 0), 0)
        const dominant = blocs.find((b) => b.statut === 'en_cours')
        return (
          <section className="carte" style={{ textAlign: 'center' }}>
            <h3>Journée clôturée ✓</h3>
            <div className="taux-suivi">
              {plan.taux_suivi != null ? Math.round(plan.taux_suivi * 100) + ' %' : '—'}
            </div>
            <p className="muet petit-texte" style={{ marginBottom: 10 }}>
              de suivi du plan · <strong>{formatHeures(minutesLoguees / 60)} h</strong> loguées aujourd'hui.
            </p>
            {dominant && (
              <div className="petit-texte">
                Jauge du bloc <strong>{dominant.nom}</strong> :{' '}
                <span className="mono">
                  {formatHeures(dominant.heures_cumulees)} / {dominant.budget_max ? formatHeures(dominant.budget_max) : '—'} h
                </span>
                {dominant.budget_max && (
                  <div className="barre" style={{ maxWidth: 260, margin: '6px auto 0' }}>
                    <span style={{ width: Math.min(100, (dominant.heures_cumulees / dominant.budget_max) * 100) + '%' }} />
                  </div>
                )}
              </div>
            )}
            <p className="muet petit-texte" style={{ marginTop: 10 }}>
              Le moteur a intégré vos validations : demain matin, le nouveau plan
              reprendra ce qui reste.
            </p>
          </section>
        )
      })()}

      {/* La liste des tâches */}
      <section className="carte">
        {infos.map((t) => (
          <div className="alerte info" key={t.id}>
            <div className="titre">{t.titre}</div>
            {allerA && t.titre.includes('Blocs') && (
              <button className="petit" style={{ marginTop: 6 }} onClick={() => allerA('blocs')}>
                Ouvrir l'écran Blocs
              </button>
            )}
          </div>
        ))}

        {tachesActives.map((t, i) => (
          <div className={'tache' + (t.statut_validation !== 'a_faire' ? ' v-' + t.statut_validation : '')} key={t.id}>
            <div className="num">{i + 1}</div>
            <div className="espace">
              <div>
                <span className={'type-tache ' + t.type}>{LIBELLE_TYPE[t.type]}</span>
                <strong>{t.titre}</strong>
              </div>
              {/* Les ressources exactes à utiliser, cliquables */}
              {t.ressources.length > 0 && (
                <div>
                  {t.ressources.map((r) =>
                    r.lien ? (
                      <a key={r.id} className="ressource-lien" href={r.lien} target="_blank" rel="noreferrer">
                        {r.nom} ↗
                      </a>
                    ) : (
                      <span key={r.id} className="ressource-sans-lien">{r.nom} (livre)</span>
                    )
                  )}
                  {allerA && (
                    <a className="ressource-lien" href="#" onClick={(e) => { e.preventDefault(); allerA('bibliotheque') }}>
                      Bibliothèque →
                    </a>
                  )}
                </div>
              )}

              {/* Routine : générer un exercice du jour (IA, ou repli plateformes) */}
              {t.type === 'routine' && t.ref_cle && !plan.cloture && (
                <div style={{ marginTop: 6 }}>
                  {/* Aucun exercice encore fixé : bouton de génération. */}
                  {!exercices[t.id]?.data && (
                    <button
                      className="secondaire petit"
                      disabled={exercices[t.id]?.chargement}
                      onClick={() => genererExercice(t)}
                    >
                      {exercices[t.id]?.chargement ? 'Génération…' : '🎲 Exercice du jour'}
                    </button>
                  )}
                  {/* Exercice fixé : bascule déballer / remballer (l'exercice reste
                      en mémoire, on ne fait que masquer ou réafficher la carte). */}
                  {exercices[t.id]?.data && (
                    <button
                      className="secondaire petit"
                      onClick={() => setExercicesOuverts((o) => ({ ...o, [t.id]: !o[t.id] }))}
                    >
                      {exercicesOuverts[t.id] ? '▾ Remballer l\'exercice' : '▸ Déballer l\'exercice du jour'}
                    </button>
                  )}
                  {exercices[t.id]?.data && exercicesOuverts[t.id] && (
                    <div className="coach-carte" style={{ marginTop: 6 }}>
                      <div className="qui">
                        {exercices[t.id].data.actif ? '🤖 Exercice généré' : 'ℹ️ Où t\'entraîner'}
                      </div>
                      <div style={{ whiteSpace: 'pre-wrap' }}>{exercices[t.id].data.exercice}</div>

                      {/* Soumettre ma réponse pour correction par l'IA */}
                      {exercices[t.id].data.actif && (
                        <div style={{ marginTop: 8 }}>
                          <textarea
                            className="mono"
                            style={{ minHeight: 120, width: '100%' }}
                            placeholder="Colle ici ta réponse / ton code…"
                            value={reponses[t.id] || ''}
                            onChange={(e) => setReponses((r) => ({ ...r, [t.id]: e.target.value }))}
                          />
                          <button
                            className="secondaire petit"
                            style={{ marginTop: 6 }}
                            disabled={evaluations[t.id]?.chargement || !(reponses[t.id] || '').trim()}
                            onClick={() => evaluerReponse(t)}
                          >
                            {evaluations[t.id]?.chargement ? 'Correction…' : '✅ Corriger ma réponse'}
                          </button>
                        </div>
                      )}

                      {/* Le retour de l'IA : verdict + pistes d'amélioration */}
                      {evaluations[t.id]?.data && (
                        <div className="coach-carte" style={{ marginTop: 8 }}>
                          <div className="qui">📝 Correction</div>
                          <div style={{ whiteSpace: 'pre-wrap' }}>{evaluations[t.id].data.retour}</div>
                        </div>
                      )}
                      {evaluations[t.id]?.erreur && (
                        <div className="petit-texte" style={{ color: 'var(--signal)', marginTop: 6 }}>
                          {evaluations[t.id].erreur}
                        </div>
                      )}
                    </div>
                  )}
                  {exercices[t.id]?.erreur && (
                    <div className="petit-texte" style={{ color: 'var(--signal)' }}>
                      {exercices[t.id].erreur}
                    </div>
                  )}
                </div>
              )}

              {/* Panneau de validation du soir */}
              {modeSoir && !plan.cloture && (
                <div style={{ marginTop: 8 }}>
                  <div className="rangee">
                    <div className="seg">
                      {['fait', 'partiel', 'non_fait'].map((s) => (
                        <button
                          key={s}
                          className={validations[t.id]?.statut === s ? 'actif-' + s : ''}
                          onClick={() => choisirStatut(t, s)}
                        >
                          {s === 'fait' ? 'Fait' : s === 'partiel' ? 'Partiel' : 'Non fait'}
                        </button>
                      ))}
                    </div>
                    <input
                      type="number" min="0" step="5" placeholder="min réelles"
                      style={{ width: 110 }}
                      value={validations[t.id]?.minutes_reelles ?? ''}
                      onChange={(e) => majValidation(t.id, 'minutes_reelles', e.target.value)}
                    />
                  </div>
                  <input
                    style={{ marginTop: 6 }}
                    placeholder="Note : ce que j'ai produit…"
                    value={validations[t.id]?.note ?? ''}
                    onChange={(e) => majValidation(t.id, 'note', e.target.value)}
                  />
                </div>
              )}

              {/* Après clôture : le verdict et la note */}
              {plan.cloture && t.statut_validation !== 'a_faire' && (
                <div className="petit-texte muet" style={{ marginTop: 4 }}>
                  {t.statut_validation === 'fait' ? '✓ fait' : t.statut_validation === 'partiel' ? '◐ partiel' : '✗ non fait'}
                  {t.minutes_reelles > 0 && <> · <span className="mono">{t.minutes_reelles} min</span></>}
                  {t.note && <> · {t.note}</>}
                </div>
              )}
            </div>
            <div className="duree mono">{t.duree_min} min</div>
          </div>
        ))}
      </section>

      {/* Contrôles du jour (masqués une fois la journée clôturée) */}
      {!plan.cloture && (
        <div className="grille-2">
          <section className="carte">
            <h3>Ajuster ma journée</h3>
            <label>Durée disponible aujourd'hui</label>
            <div className="rangee" style={{ flexWrap: 'wrap', gap: 6 }}>
              {[
                { label: '30 min', val: 30 },
                { label: '1 h',    val: 60 },
                { label: '1h30',   val: 90 },
                { label: '2 h',    val: 120 },
                { label: '3 h',    val: 180 },
              ].map(({ label, val }) => (
                <button
                  key={val}
                  className={'secondaire petit' + (Number(minutes) === val ? ' actif' : '')}
                  onClick={() => { setMinutes(String(val)); regenerer(val) }}
                >
                  {label}
                </button>
              ))}
            </div>
            <div className="rangee" style={{ marginTop: 8 }}>
              <input
                type="number" min="0" step="5" placeholder="autre (en minutes)"
                style={{ width: 160 }}
                value={minutes} onChange={(e) => setMinutes(e.target.value)}
              />
              <button className="secondaire" disabled={!minutes} onClick={() => regenerer(minutes)}>
                Recalculer
              </button>
            </div>
            <form onSubmit={ajusterEnLangageNaturel} style={{ marginTop: 12 }}>
              <label>…ou en langage libre {coach.actif ? '(coach IA actif)' : '(sans IA : indiquez une durée)'}</label>
              <div className="rangee">
                <input
                  className="espace"
                  placeholder="« je n'ai que 45 minutes », « j'ai 2 h »…"
                  value={texteLibre} onChange={(e) => setTexteLibre(e.target.value)}
                />
                <button type="submit" className="secondaire" disabled={!texteLibre.trim()}>Ajuster</button>
              </div>
            </form>
            <p className="petit-texte muet" style={{ marginTop: 8 }}>
              Le moteur recalcule le plan avec ce budget — les priorités, elles, ne bougent jamais.
            </p>
            <button className="secondaire petit" onClick={() => regenerer(null)}>
↻ Régénérer avec le budget par défaut
            </button>
          </section>

          <section className="carte">
            <h3>Validation du soir</h3>
            {!modeSoir ? (
              <>
                <p className="petit-texte muet">
                  Le soir venu : si vous avez suivi le plan, un seul clic suffit.
                  Les minutes remontent aux étapes et font monter la jauge horaire
                  du bloc dominant.
                </p>
                <div className="rangee">
                  <button className="succes" onClick={cloturerToutFait}>
✓ J'ai suivi mon plan
                  </button>
                  <button className="signal" onClick={() => setModeSoir(true)}>
                    Détailler (fait / partiel / non fait)
                  </button>
                </div>
              </>
            ) : (
              <>
                <p className="petit-texte muet">
                  Renseignez chaque tâche ci-dessus, puis clôturez. Une tâche non
                  renseignée sera comptée « non faite » (et reportée par le moteur).
                </p>
                <div className="rangee">
                  <button className="signal" onClick={cloturer}>Clôturer ma journée</button>
                  <button className="secondaire" onClick={() => setModeSoir(false)}>Annuler</button>
                </div>
              </>
            )}
          </section>
        </div>
      )}
    </>
  )
}
