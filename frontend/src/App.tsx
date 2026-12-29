import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import RequireAuth from "./components/RequireAuth";
import Home from "./pages/Home";
import ItemDetail from "./pages/ItemDetail";
import Items from "./pages/Items";
import Login from "./pages/Login";
import Preview from "./pages/Preview";
import Signup from "./pages/Signup";

export default function App() {
  return (
    //here routing is defined for the application. The routes are defined using the `Routes` and `Route` components from `react-router-dom`. 
    // The `RequireAuth` component is used to protect certain routes that require authentication. 
    // The `Layout` component is used to provide a consistent layout for the protected routes.
    <Routes>
      <Route path="/" element={<Preview />} />
      <Route path="/login" element={<Login />} />
      <Route path="/signup" element={<Signup />} />
      <Route element={<RequireAuth />}>
        <Route element={<Layout />}>
          <Route path="/workspace" element={<Home />} />
          <Route path="/items" element={<Items />} />
          <Route path="/items/:itemId" element={<ItemDetail />} />
        </Route>
      </Route>
    </Routes>
  );
}