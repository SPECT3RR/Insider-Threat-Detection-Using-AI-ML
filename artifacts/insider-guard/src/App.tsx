import { Switch, Route, Router as WouterRouter, useLocation } from "wouter";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "@/components/ui/toaster";
import { TooltipProvider } from "@/components/ui/tooltip";
import { setAuthTokenGetter } from "@workspace/api-client-react";
import { useEffect } from "react";

import { Layout } from "@/components/layout";
import Login from "@/pages/login";
import Register from "@/pages/register";
import Dashboard from "@/pages/dashboard";
import Alerts from "@/pages/alerts";
import Investigation from "@/pages/investigation";
import UploadLogs from "@/pages/upload";
import Events from "@/pages/events";
import AuditLog from "@/pages/audit";
import Settings from "@/pages/settings";
import NotFound from "@/pages/not-found";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: false,
    },
  },
});

setAuthTokenGetter(() => localStorage.getItem("insider_guard_token"));

function PrivateRoute({ component: Component }: { component: React.ComponentType }) {
  const [location, setLocation] = useLocation();
  const token = localStorage.getItem("insider_guard_token");

  useEffect(() => {
    if (!token) {
      setLocation("/login");
    }
  }, [token, setLocation]);

  if (!token) return null;

  return (
    <Layout>
      <Component />
    </Layout>
  );
}

function RedirectToDashboard() {
  const [, setLocation] = useLocation();
  useEffect(() => {
    setLocation("/dashboard");
  }, [setLocation]);
  return null;
}

function DashboardPage() { return <PrivateRoute component={Dashboard} />; }
function AlertsPage() { return <PrivateRoute component={Alerts} />; }
function InvestigationPage() { return <PrivateRoute component={Investigation} />; }
function UploadPage() { return <PrivateRoute component={UploadLogs} />; }
function EventsPage() { return <PrivateRoute component={Events} />; }
function AuditPage() { return <PrivateRoute component={AuditLog} />; }
function SettingsPage() { return <PrivateRoute component={Settings} />; }

function Router() {
  return (
    <Switch>
      <Route path="/login" component={Login} />
      <Route path="/register" component={Register} />
      <Route path="/dashboard" component={DashboardPage} />
      <Route path="/alerts" component={AlertsPage} />
      <Route path="/investigation/:id" component={InvestigationPage} />
      <Route path="/upload" component={UploadPage} />
      <Route path="/events" component={EventsPage} />
      <Route path="/audit" component={AuditPage} />
      <Route path="/settings" component={SettingsPage} />
      <Route path="/" component={RedirectToDashboard} />
      <Route component={NotFound} />
    </Switch>
  );
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <TooltipProvider>
        <WouterRouter base={import.meta.env.BASE_URL.replace(/\/$/, "")}>
          <Router />
        </WouterRouter>
        <Toaster />
      </TooltipProvider>
    </QueryClientProvider>
  );
}

export default App;
