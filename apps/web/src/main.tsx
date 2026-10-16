import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import Storefront from "./Storefront";
import "./styles.css";

const root = document.getElementById("root");
if (!root) throw new Error("Application root is missing");
const shop = window.location.pathname === "/shop" || window.location.pathname === "/shop/";
document.title = shop ? "Dukaan Dost | Customer shop" : "Dukaan Dost | Seller workspace";
createRoot(root).render(<StrictMode>{shop ? <Storefront /> : <App />}</StrictMode>);
