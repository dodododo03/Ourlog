import { createRoot } from "react-dom/client";
import App from "./App";
import { startTheme } from "./lib/theme";
import "./styles/tokens.css";
import "./index.css";
import "./styles/diary.css";

startTheme();
createRoot(document.getElementById("root")!).render(<App />);
