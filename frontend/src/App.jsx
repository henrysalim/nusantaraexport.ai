import { Routes, Route, useLocation } from "react-router-dom";
import { useEffect, useRef } from "react";
import { AuthProvider } from "./context/AuthContext";
import { SubscriptionProvider } from "./context/SubscriptionContext";
import { ActiveProductProvider } from "./context/ActiveProductContext";
import { AssistantProvider } from "./context/AssistantContext";
import ProtectedRoute from "./components/ProtectedRoute";
import Navbar from "./components/Navbar";
import Footer from "./components/Footer";
import AccessibilityTools from "./components/AccessibilityTools";
import LandingPage from "./pages/LandingPage";
import DemoPage from "./pages/DemoPage";
import LoginPage from "./pages/LoginPage";
import ProfilePage from "./pages/ProfilePage";
import ContactPage from "./pages/ContactPage";
import CommunityPage from "./pages/CommunityPage";
import PostDetailPage from "./pages/PostDetailPage";
import MarketplacePage from "./pages/MarketplacePage";
import FloatingChatButtons from "./components/FloatingChatButtons";
import PartnershipPage from "./pages/PartnershipPage";
import PricingPage from "./pages/PricingPage";
import CatalogPage, { CatalogDetailPage } from "./pages/CatalogPage";
import RFQPage from "./pages/RFQPage";
import VerifyBadgePage from "./pages/VerifyBadgePage";
import JourneyPage from "./pages/JourneyPage";
import AITransparencyPage from "./pages/AITransparencyPage";

function AppContent() {
  const location = useLocation();
  const lastPathname = useRef(location.pathname);

  useEffect(() => {
    // Hanya scroll jika pathname BENAR-BENAR berubah (Navigasi)
    // Agar saat refresh browser bisa mengembalikan posisi scroll asli
    if (lastPathname.current !== location.pathname) {
      window.scrollTo(0, 0);
      lastPathname.current = location.pathname;
    }
  }, [location.pathname]);

  return (
    <div className="relative">
      <AccessibilityTools />
      <Navbar />
      <main id="main-content">
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/demo" element={
            <ProtectedRoute>
              <DemoPage />
            </ProtectedRoute>
          } />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/profil" element={
            <ProtectedRoute>
              <ProfilePage />
            </ProtectedRoute>
          } />
          <Route path="/kontak" element={<ContactPage />} />
          <Route path="/komunitas" element={<CommunityPage />} />
          <Route path="/komunitas/diskusi/:postId" element={<PostDetailPage />} />
          <Route path="/marketplace" element={<MarketplacePage />} />
          <Route path="/kemitraan" element={<PartnershipPage />} />
          <Route path="/langganan" element={<PricingPage />} />
          <Route path="/katalog" element={<CatalogPage />} />
          <Route path="/transparansi-ai" element={<AITransparencyPage />} />
          <Route path="/katalog/:id" element={<CatalogDetailPage />} />
          <Route path="/verifikasi/:id" element={<VerifyBadgePage />} />
          <Route path="/perjalanan" element={
            <ProtectedRoute>
              <JourneyPage />
            </ProtectedRoute>
          } />
          <Route path="/rfq" element={
            <ProtectedRoute>
              <RFQPage />
            </ProtectedRoute>
          } />
        </Routes>
      </main>
      <Footer />
      <FloatingChatButtons />
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <SubscriptionProvider>
        <ActiveProductProvider>
          <AssistantProvider>
            <AppContent />
          </AssistantProvider>
        </ActiveProductProvider>
      </SubscriptionProvider>
    </AuthProvider>
  );
}

