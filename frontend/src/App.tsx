import { BrowserRouter, Route, Routes } from 'react-router'
import Layout from './Layout'
import Approvals from './pages/Approvals'
import Audit from './pages/Audit'
import Inbox from './pages/Inbox'
import RunPage from './pages/Run'
import Request from './pages/Request'
import Runs from './pages/Runs'
import Systems from './pages/Systems'
import { SessionProvider } from './session'

export default function App() {
  return (
    <SessionProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={<Inbox />} />
            <Route path="/request" element={<Request />} />
            <Route path="/runs" element={<Runs />} />
            <Route path="/runs/:id" element={<RunPage />} />
            <Route path="/approvals" element={<Approvals />} />
            <Route path="/audit" element={<Audit />} />
            <Route path="/systems" element={<Systems />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </SessionProvider>
  )
}
