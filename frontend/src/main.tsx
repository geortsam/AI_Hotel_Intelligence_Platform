import React from 'react'
import ReactDOM from 'react-dom/client'

import App from './App'
import { initTheme } from './lib/theme'
import './styles/index.css'

const rootElement = document.getElementById('root')
if (!rootElement) {
  throw new Error('Root element #root was not found in index.html')
}

// `public/theme-init.js` set the theme before the first paint; from here this module keeps it.
initTheme()

ReactDOM.createRoot(rootElement).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
