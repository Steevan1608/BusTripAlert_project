import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import Navbar from './components/Navbar';
import ProtectedRoute from './components/ProtectedRoute';
import { AuthProvider } from './context/AuthContext';
import AdminDashboard from './pages/AdminDashboard';
import DemoDashboard from './pages/DemoDashboard';
import DemoLoginPage from './pages/DemoLoginPage';
import HomePage from './pages/HomePage';
import LoginPage from './pages/LoginPage';
import OperatorDashboard from './pages/OperatorDashboard';
import PassengerDashboard from './pages/PassengerDashboard';
import ProfilePage from './pages/ProfilePage';
import RegisterPage from './pages/RegisterPage';
import UnauthorizedPage from './pages/UnauthorizedPage';
import FleetRoutesPage from './pages/FleetRoutesPage';
import GeographyPage from './pages/GeographyPage';
import RouteMasterPage from './pages/RouteMasterPage';
import GeographyAdminPage from './pages/GeographyAdminPage';

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Navbar />
        <main>
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage defaultMode="PASSENGER" />} />
            <Route
              path="/register/operator"
              element={<RegisterPage defaultMode="OPERATOR" />}
            />
            <Route path="/demo-login" element={<DemoLoginPage />} />
            <Route path="/geography" element={<GeographyPage />} />
            <Route path="/routes" element={<RouteMasterPage />} />
            <Route
              path="/admin/geography"
              element={
                <ProtectedRoute allowedRoles={['ADMIN']}>
                  <GeographyAdminPage />
                </ProtectedRoute>
              }
            />
            <Route path="/unauthorized" element={<UnauthorizedPage />} />

            <Route
              path="/dashboard/passenger"
              element={
                <ProtectedRoute allowedRoles={['PASSENGER']}>
                  <PassengerDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/dashboard/operator"
              element={
                <ProtectedRoute allowedRoles={['OPERATOR']}>
                  <OperatorDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/dashboard/admin"
              element={
                <ProtectedRoute allowedRoles={['ADMIN']}>
                  <AdminDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/dashboard/demo"
              element={
                <ProtectedRoute allowedRoles={['DEMO', 'ADMIN']}>
                  <DemoDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/profile"
              element={
                <ProtectedRoute>
                  <ProfilePage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/fleet-routes"
              element={
                <ProtectedRoute allowedRoles={['OPERATOR', 'ADMIN']}>
                  <FleetRoutesPage />
                </ProtectedRoute>
              }
            />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </BrowserRouter>
    </AuthProvider>
  );
}
