import "@fontsource-variable/sofia-sans";
import "@fontsource-variable/sofia-sans-extra-condensed";
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { Story } from "./story/Story";
import "./styles.css";

/** The story opens first. The address ends in #desk for the working app, so either one can be shared. */
function Site() {
  const [desk, setDesk] = useState(location.hash === "#desk");
  useEffect(() => {
    const follow = () => { setDesk(location.hash === "#desk"); scrollTo(0, 0); };
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);
  return desk ? <App onStory={() => { location.hash = ""; }} /> : <Story onDesk={() => { location.hash = "desk"; }} />;
}

createRoot(document.getElementById("root")!).render(<StrictMode><Site /></StrictMode>);
