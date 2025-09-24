import React from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { useSelector } from 'react-redux';
import { RootState } from './store/store';

// Layout Components
import Layout from './components/Layout/Layout';
import AuthLayout from './components/Layout/AuthLayout';

// Page Components
import Dashboard from './pages/Dashboard/Dashboard';
import Login from './pages/Auth/Login';
import MapView from './pages/Map/MapView';
import DocumentManagement from './pages/Documents/DocumentManagement';
import FRAClaimsManagement from './pages/FRAClaims/FRAClaimsManagement';
import AssetViewer from './pages/Assets/AssetViewer';
import SchemeConvergence from './pages/Schemes/SchemeConvergence';
import UserManagement from './pages/Admin/UserManagement';
import SystemSettings from './pages/Admin/SystemSettings';
import Reports from './pages/Reports/Reports';
import Profile from './pages/Profile/Profile';

// Error Pages
import NotFound from './pages/Error/NotFound';

// Loading Component
import LoadingSpinner from './components/UI/LoadingSpinner';

function App() {
  const { isAuthenticated, isLoading } = useSelector((state: RootState) => state.auth);

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <LoadingSpinner size="large" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <Routes>
        {/* Public Routes */}
        <Route path="/login" element={
          <AuthLayout>
            <Login />
          </AuthLayout>
        } />

        {/* Protected Routes */}
        <Route path="/" element={
          isAuthenticated ? (
            <Layout>
              <Dashboard />
            </Layout>
          ) : (
            <Navigate to="/login" replace />
          )
        } />

        <Route path="/map" element={
          isAuthenticated ? (
            <Layout>
              <MapView />
            </Layout>
          ) : (
            <Navigate to="/login" replace />
          )
        } />

        <Route path="/documents" element={
          isAuthenticated ? (
            <Layout>
              <DocumentManagement />
            </Layout>
          ) : (
            <Navigate to="/login" replace />
          )
        } />

        <Route path="/fra-claims" element={
          isAuthenticated ? (
            <Layout>
              <FRAClaimsManagement />
            </Layout>
          ) : (
            <Navigate to="/login" replace />
          )
        } />

        <Route path="/assets" element={
          isAuthenticated ? (
            <Layout>
              <AssetViewer />
            </Layout>
          ) : (
            <Navigate to="/login" replace />
          )
        } />

        <Route path="/schemes" element={
          isAuthenticated ? (
            <Layout>
              <SchemeConvergence />
            </Layout>
          ) : (
            <Navigate to="/login" replace />
          )
        } />

        <Route path="/reports" element={
          isAuthenticated ? (
            <Layout>
              <Reports />
            </Layout>
          ) : (
            <Navigate to="/login" replace />
          )
        } />

        <Route path="/profile" element={
          isAuthenticated ? (
            <Layout>
              <Profile />
            </Layout>
          ) : (
            <Navigate to="/login" replace />
          )
        } />

        {/* Admin Routes */}
        <Route path="/admin/users" element={
          isAuthenticated ? (
            <Layout>
              <UserManagement />
            </Layout>
          ) : (
            <Navigate to="/login" replace />
          )
        } />

        <Route path="/admin/settings" element={
          isAuthenticated ? (
            <Layout>
              <SystemSettings />
            </Layout>
          ) : (
            <Navigate to="/login" replace />
          )
        } />

        {/* Error Routes */}
        <Route path="/404" element={<NotFound />} />
        <Route path="*" element={<Navigate to="/404" replace />} />
      </Routes>
    </div>
  );
}

export default App;