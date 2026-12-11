import { createRoot } from "react-dom/client";
import "@fontsource/cormorant-garamond/latin-600.css";
import "@fontsource/cormorant-garamond/latin-600-italic.css";
import "@fontsource/playfair-display/latin-500.css";
import "@fontsource/dm-sans/latin-400.css";
import "@fontsource/dm-sans/latin-600.css";
import "@fontsource/caveat/latin-600.css";
import { Website } from "./Website";
import { Staff } from "./Staff";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  location.pathname === "/staff" ? <Staff /> : <Website />,
);
