import { useEffect, useState } from "react";
import { Routes, Route } from "react-router-dom";
import Sidebar from "./components/Sidebar.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Compare from "./pages/Compare.jsx";
import LiveChecker from "./pages/LiveChecker.jsx";
import Responses from "./pages/Responses.jsx";
import ReviewQueue from "./pages/ReviewQueue.jsx";
import Policies from "./pages/Policies.jsx";
import KnowledgeBase from "./pages/KnowledgeBase.jsx";
import AuditLogs from "./pages/AuditLogs.jsx";
import Feedback from "./pages/Feedback.jsx";
import { api } from "./services/api.js";

export default function App() {
  const [demoMode, setDemoMode] = useState(null);

  useEffect(() => {
    api.health().then((h) => setDemoMode(h.demo_mode)).catch(() => setDemoMode(true));
  }, []);

  return (
    <div className="flex min-h-screen">
      <Sidebar demoMode={demoMode} />
      <main className="flex-1 min-w-0">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/compare" element={<Compare />} />
          <Route path="/checker" element={<LiveChecker />} />
          <Route path="/responses" element={<Responses />} />
          <Route path="/reviews" element={<ReviewQueue />} />
          <Route path="/policies" element={<Policies />} />
          <Route path="/knowledge" element={<KnowledgeBase />} />
          <Route path="/audit" element={<AuditLogs />} />
          <Route path="/feedback" element={<Feedback />} />
        </Routes>
      </main>
    </div>
  );
}
