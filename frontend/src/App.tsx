import { AuthProvider } from "@/app/AuthContext";
import { AppRouter } from "@/routes/AppRouter";

export default function App() {
  return (
    <AuthProvider>
      <AppRouter />
    </AuthProvider>
  );
}
