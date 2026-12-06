import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { Skeleton } from './components/ui'
import Overview from './pages/Overview'
import Login from './pages/Login'
import NotFound from './pages/NotFound'

const Detect = lazy(() => import('./pages/Detect'))
const RoadMap = lazy(() => import('./pages/RoadMap'))
const Reports = lazy(() => import('./pages/Reports'))
const ReportDetailPage = lazy(() => import('./pages/ReportDetail'))
const Analytics = lazy(() => import('./pages/Analytics'))
const Settings = lazy(() => import('./pages/Settings'))

function Fallback() {
  return (
    <div className="space-y-4 p-6" aria-busy="true" aria-label="Loading page">
      <Skeleton className="h-8 w-56" />
      <Skeleton className="h-64 w-full" />
    </div>
  )
}

export default function App() {
  return (
    <Suspense fallback={<Fallback />}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route element={<Layout />}>
          <Route index element={<Overview />} />
          <Route path="detect" element={<Detect />} />
          <Route path="map" element={<RoadMap />} />
          <Route path="reports" element={<Reports />} />
          <Route path="reports/:id" element={<ReportDetailPage />} />
          <Route path="analytics" element={<Analytics />} />
          <Route path="settings" element={<Settings />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
  )
}
