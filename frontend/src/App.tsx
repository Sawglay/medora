import { ReactNode } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { buttonClass, Loading } from "./components/ui";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { LangProvider, useLang } from "./contexts/LangContext";
import { PublicLayout } from "./layouts/PublicLayout";
import { StaffLayout } from "./layouts/StaffLayout";
import { Login, SignUp, StaffLogin } from "./pages/Auth";
import Landing from "./pages/Landing";
import Appointments from "./pages/patient/Appointments";
import Book from "./pages/patient/Book";
import Chat from "./pages/patient/Chat";
import Doctors from "./pages/patient/Doctors";
import Portal from "./pages/patient/Portal";
import Profile from "./pages/patient/Profile";
import RegisterForm from "./pages/patient/RegisterForm";
import Admin from "./pages/staff/Admin";
import StaffAppointments from "./pages/staff/Appointments";
import BedManagement from "./pages/staff/BedManagement";
import Calendar from "./pages/staff/Calendar";
import Dashboard from "./pages/staff/Dashboard";
import Departments from "./pages/staff/Departments";
import StaffDoctors from "./pages/staff/Doctors";
import Patients from "./pages/staff/Patients";

function PatientOnly({ children }: { children: ReactNode }) {
  const { user, ready } = useAuth();
  const location = useLocation();
  if (!ready) return <div className="p-6"><Loading /></div>;
  if (!user) return <Navigate to="/login" state={{ from: location.pathname + location.search }} replace />;
  if (user.role !== "patient") return <Navigate to="/staff" replace />;
  return <>{children}</>;
}

function NotFound() {
  const { t } = useLang();
  return <div className="mx-auto max-w-md px-4 py-16 text-center"><h1 className="text-2xl font-bold">{t("notFoundTitle")}</h1><Link to="/" className={`${buttonClass("secondary")} mt-4`}>{t("goHome")}</Link></div>;
}

export default function App() {
  return <LangProvider><AuthProvider><BrowserRouter><Routes>
    <Route element={<PublicLayout />}>
      <Route index element={<Landing />} /><Route path="login" element={<Login />} /><Route path="signup" element={<SignUp />} />
      <Route path="doctors" element={<Doctors />} /><Route path="book" element={<Book />} />
      <Route path="portal" element={<PatientOnly><Portal /></PatientOnly>} /><Route path="register" element={<PatientOnly><RegisterForm /></PatientOnly>} />
      <Route path="chat" element={<PatientOnly><Chat /></PatientOnly>} /><Route path="appointments" element={<PatientOnly><Appointments /></PatientOnly>} />
      <Route path="profile" element={<PatientOnly><Profile /></PatientOnly>} /><Route path="*" element={<NotFound />} />
    </Route>
    <Route path="staff/login" element={<StaffLogin />} />
    <Route path="staff" element={<StaffLayout />}>
      <Route index element={<Dashboard />} /><Route path="analytics" element={<Dashboard analytics />} /><Route path="beds" element={<BedManagement />} /><Route path="patients" element={<Patients />} /><Route path="appointments" element={<StaffAppointments />} />
      <Route path="calendar" element={<Calendar />} /><Route path="doctors" element={<StaffDoctors />} /><Route path="departments" element={<Departments />} /><Route path="admin" element={<Admin />} />
    </Route>
  </Routes></BrowserRouter></AuthProvider></LangProvider>;
}

