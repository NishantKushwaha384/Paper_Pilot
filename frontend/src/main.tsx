import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import './index.css'
import Library from './pages/Library'
import Workspace from './pages/Workspace'

createRoot(document.getElementById('root')!).render(
  <BrowserRouter>
    <Routes>
      <Route path="/" element={<Library />} />
      <Route path="/papers/:id" element={<Workspace />} />
    </Routes>
  </BrowserRouter>,
)
