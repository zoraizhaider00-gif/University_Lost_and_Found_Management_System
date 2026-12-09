import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { GuestOnly, RequireAuth, RequireStaff } from "./components/guards";
import ClaimForm from "./pages/ClaimForm";
import Dashboard from "./pages/Dashboard";
import ForgotPassword from "./pages/ForgotPassword";
import Home from "./pages/Home";
import ItemDetail from "./pages/ItemDetail";
import Login from "./pages/Login";
import MyClaims from "./pages/MyClaims";
import MyReports from "./pages/MyReports";
import NotFound from "./pages/NotFound";
import Notifications from "./pages/Notifications";
import Register from "./pages/Register";
import ReportForm from "./pages/ReportForm";
import ResetPassword from "./pages/ResetPassword";
import Search from "./pages/Search";
import StaffActivity from "./pages/StaffActivity";
import StaffClaims from "./pages/StaffClaims";
import StaffLookups from "./pages/StaffLookups";
import StaffReports from "./pages/StaffReports";
import StaffUsers from "./pages/StaffUsers";

// All the pages of the website (React Router).
export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        {/* Open to visitors */}
        <Route index element={<GuestOnly><Home /></GuestOnly>} />
        <Route path="login" element={<GuestOnly><Login /></GuestOnly>} />
        <Route path="register" element={<GuestOnly><Register /></GuestOnly>} />
        <Route path="forgot-password" element={<ForgotPassword />} />
        {/* The page that the password reset e-mail opens */}
        <Route path="reset-password" element={<ResetPassword />} />

        {/* Only for logged-in users */}
        <Route element={<RequireAuth />}>
          <Route path="dashboard" element={<Dashboard />} />
          <Route path="items" element={<Search key="lost" kind="lost" />} />
          <Route path="found" element={<Search key="found" kind="found" />} />
          <Route path="items/:id" element={<ItemDetail />} />
          <Route path="items/:id/edit" element={<ReportForm />} />
          <Route path="items/:id/claim" element={<ClaimForm />} />
          <Route path="report" element={<ReportForm />} />
          <Route path="report/:type" element={<ReportForm />} />
          <Route path="my/reports" element={<MyReports />} />
          <Route path="my/claims" element={<MyClaims />} />
          <Route path="notifications" element={<Notifications />} />

          {/* Only for staff */}
          <Route element={<RequireStaff />}>
            <Route path="staff/reports" element={<StaffReports />} />
            <Route path="staff/claims" element={<StaffClaims />} />
            <Route path="staff/activity" element={<StaffActivity />} />
            <Route path="staff/users" element={<StaffUsers />} />
            <Route path="staff/categories" element={<StaffLookups key="categories" kind="categories" />} />
            <Route path="staff/locations" element={<StaffLookups key="locations" kind="locations" />} />
          </Route>
        </Route>

        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
