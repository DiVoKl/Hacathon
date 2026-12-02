import Sidebar from "@/components/Sidebar";
import TopBar from "@/components/TopBar";
import RecoveryEngine from "@/components/RecoveryEngine";

export default function Layout({ children }) {
  return (
    <div className="flex min-h-screen bg-background">
      <RecoveryEngine />
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar />
        <main className="min-w-0 flex-1 p-2.5 sm:p-4">{children}</main>
      </div>
    </div>
  );
}