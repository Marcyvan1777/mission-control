// main.jsx — Point d'entrée du frontend React.
// Monte le composant racine <App/> dans la <div id="root"> de index.html.
import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import './styles.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
)
