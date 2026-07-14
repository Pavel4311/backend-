import React, { useEffect, useState } from 'react'
import LoginForm from './components/LoginForm.jsx'
import ListView from './components/ListView.jsx'
import DetailView from './components/DetailView.jsx'
import CreateModal from './components/CreateModal.jsx'

export default function App() {
  const [auth, setAuth] = useState(() => {
    try {
      const raw = localStorage.getItem('approval_auth')
      return raw ? JSON.parse(raw) : null
    } catch {
      return null
    }
  })
  const [route, setRoute] = useState({ name: 'list' })
  const [creating, setCreating] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    if (auth) localStorage.setItem('approval_auth', JSON.stringify(auth))
  }, [auth])

  if (!auth) {
    return (
      <div className="app">
        <LoginForm onLogin={setAuth} />
      </div>
    )
  }

  if (route.name === 'detail') {
    return (
      <div className="app">
        <DetailView
          auth={auth}
          requestId={route.id}
          onBack={() => {
            setRoute({ name: 'list' })
            setReloadKey((k) => k + 1)
          }}
        />
      </div>
    )
  }

  return (
    <div className="app">
      <ListView
        auth={auth}
        reloadKey={reloadKey}
        onOpen={(id) => setRoute({ name: 'detail', id })}
        onCreate={() => setCreating(true)}
        onLogout={() => {
          localStorage.removeItem('approval_auth')
          setAuth(null)
          setRoute({ name: 'list' })
        }}
      />
      {creating && (
        <CreateModal
          auth={auth}
          onClose={() => setCreating(false)}
          onCreated={() => {
            setCreating(false)
            setReloadKey((k) => k + 1)
          }}
        />
      )}
    </div>
  )
}
