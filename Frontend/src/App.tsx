import { useEffect, type ReactNode } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ErrorBoundary } from '@/components/error-boundary';
import { Toaster } from '@/components/ui/toaster';
import { TooltipProvider } from '@/components/ui/tooltip';
import NotFound from '@/pages/not-found';
import Login from '@/pages/login';
import Register from '@/pages/register';
import ForgotPassword from '@/pages/forgot-password';
import ResetPassword from '@/pages/reset-password';
import AuthConfirmation from '@/pages/auth-confirmation';
import { FoundationHome, ProfilePage } from '@/pages/foundation';
import UserManagement from '@/pages/user-management';
import SalesReportsPage from '@/pages/sales-reports';
import { AdminDashboardPage, ClientCataloguePage } from '@/pages/operations';
import { AuthProvider, useAuth } from '@/hooks/use-auth';
import { AdminInventoryAlertHost } from '@/components/inventory-alerts';
import { getRole } from '@/lib/supabase';
import {
  Route,
  Switch,
  useLocation,
  Router as WouterRouter,
} from 'wouter';

const queryClient = new QueryClient();

function LoadingScreen() {
  return (
    <main className="flex min-h-[100dvh] items-center justify-center bg-background p-6">
      <div className="w-full max-w-sm space-y-4" aria-label="Loading workspace">
        <div className="h-3 w-28 animate-pulse rounded bg-muted" />
        <div className="h-10 w-3/4 animate-pulse rounded bg-muted" />
        <div className="h-24 animate-pulse rounded-xl bg-muted" />
      </div>
    </main>
  );
}

function AccessBoundary() {
  const { user, logout, profileError, refreshUser } = useAuth();
  return (
    <main className="flex min-h-[100dvh] items-center justify-center bg-background p-6">
      <section className="w-full max-w-lg rounded-2xl border border-border bg-card p-8 text-center shadow-sm">
        <div className="mx-auto flex size-12 items-center justify-center rounded-xl bg-accent text-accent-foreground">
          <span className="font-serif text-xl font-extrabold">!</span>
        </div>
        <p className="mt-6 font-mono text-[10px] uppercase tracking-[0.18em] text-primary">Access boundary</p>
        <h1 className="mt-3 font-serif text-3xl font-extrabold tracking-tight">{profileError ? 'Unable to verify workspace' : 'Role assignment required'}</h1>
        <p className="mx-auto mt-3 max-w-md text-sm leading-6 text-muted-foreground">
          {profileError
            ? profileError
            : user?.profile?.approval_status === 'pending'
            ? 'Your account is pending approval. An administrator must review your registration before you can access the system.'
            : user?.profile?.approval_status === 'rejected'
              ? 'This registration was not approved. Contact the system administrator for help.'
              : 'This account is not assigned an active workspace role. Ask your system administrator for help.'}
        </p>
        <p className="mt-4 break-all font-mono text-[10px] text-muted-foreground" data-testid="text-unassigned-user">{user?.email ?? user?.id}</p>
        {profileError && <button onClick={() => void refreshUser()} className="mt-5 inline-flex h-10 items-center justify-center rounded-md border border-border px-5 text-sm font-semibold" data-testid="button-retry-profile">Retry workspace check</button>}
        <button onClick={() => void logout()} className="mt-7 inline-flex h-10 items-center justify-center rounded-md bg-primary px-5 text-sm font-semibold text-primary-foreground" data-testid="button-boundary-logout">Sign out</button>
      </section>
    </main>
  );
}

function Protected({ role, children }: { role: 'admin' | 'manager' | 'client'; children: ReactNode }) {
  const { user, isLoading } = useAuth();
  const [, setLocation] = useLocation();

  useEffect(() => {
    if (!isLoading && !user) setLocation('/login');
    if (!isLoading && user) {
      const actualRole = getRole(user);
      if (!actualRole) return;
      if (actualRole !== role) setLocation(`/${actualRole}`);
    }
  }, [isLoading, role, setLocation, user]);

  if (isLoading) return <LoadingScreen />;
  if (!user) return <LoadingScreen />;
  if (!getRole(user)) return <AccessBoundary />;
  if (getRole(user) !== role) return <LoadingScreen />;
  return <>{children}</>;
}

function Home() {
  const { user, isLoading } = useAuth();
  const [, setLocation] = useLocation();

  useEffect(() => {
    if (!isLoading) setLocation(user ? `/${getRole(user) ?? 'login'}` : '/login');
  }, [isLoading, setLocation, user]);
  return <LoadingScreen />;
}

function Router() {
  return (
    // Keep a shared shell (sidebar, navbar) outside the boundary so it
    // survives a page crash.
    <RoutedErrorBoundary>
      <>
      <AdminInventoryAlertHost />
      <Switch>
        <Route path="/login" component={Login} />
        <Route path="/register" component={Register} />
        <Route path="/forgot-password" component={ForgotPassword} />
        <Route path="/reset-password" component={ResetPassword} />
        <Route path="/auth/callback" component={AuthConfirmation} />
        <Route path="/admin">
          <Protected role="admin"><AdminDashboardPage view="home" /></Protected>
        </Route>
        <Route path="/admin/profile">
          <Protected role="admin"><ProfilePage role="admin" /></Protected>
        </Route>
        <Route path="/admin/users">
          <Protected role="admin"><UserManagement /></Protected>
        </Route>
        <Route path="/admin/sales-reports">
          <Protected role="admin"><SalesReportsPage role="admin" /></Protected>
        </Route>
        <Route path="/admin/orders">
          <Protected role="admin"><AdminDashboardPage view="orders" /></Protected>
        </Route>
        <Route path="/admin/inventory">
          <Protected role="admin"><AdminDashboardPage view="inventory" /></Protected>
        </Route>
        <Route path="/manager">
          <Protected role="manager"><AdminDashboardPage view="home" role="manager" /></Protected>
        </Route>
        <Route path="/manager/profile">
          <Protected role="manager"><ProfilePage role="manager" /></Protected>
        </Route>
        <Route path="/manager/inventory">
          <Protected role="manager"><AdminDashboardPage view="inventory" role="manager" /></Protected>
        </Route>
        <Route path="/manager/sales-reports">
          <Protected role="manager"><SalesReportsPage role="manager" /></Protected>
        </Route>
        <Route path="/manager/orders">
          <Protected role="manager"><AdminDashboardPage view="orders" role="manager" /></Protected>
        </Route>
        <Route path="/client">
          <Protected role="client"><ClientCataloguePage view="home" /></Protected>
        </Route>
        <Route path="/client/profile">
          <Protected role="client"><ProfilePage role="client" /></Protected>
        </Route>
        <Route path="/client/catalogue">
          <Protected role="client"><ClientCataloguePage view="catalogue" /></Protected>
        </Route>
        <Route path="/client/tracking">
          <Protected role="client"><ClientCataloguePage view="tracking" /></Protected>
        </Route>
        <Route path="/client/history">
          <Protected role="client"><ClientCataloguePage view="history" /></Protected>
        </Route>
        <Route path="/" component={Home} />
        <Route component={NotFound} />
      </Switch>
      </>
    </RoutedErrorBoundary>
  );
}

function RoutedErrorBoundary({ children }: { children: ReactNode }) {
  const [location] = useLocation();
  return <ErrorBoundary resetKey={location}>{children}</ErrorBoundary>;
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <TooltipProvider>
        <AuthProvider>
          <WouterRouter base={import.meta.env.BASE_URL.replace(/\/$/, '')}>
            <Router />
          </WouterRouter>
        </AuthProvider>
        <Toaster />
      </TooltipProvider>
    </QueryClientProvider>
  );
}

export default App;
