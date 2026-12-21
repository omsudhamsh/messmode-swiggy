import { useEffect } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { toast } from "@/lib/toast";

/** Show a clear post-OAuth result and remove the callback flag from the URL. */
export function IntegrationNotice() {
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const result = params.get("swiggy");
    if (result !== "linked" && result !== "error") return;

    if (result === "linked") {
      toast("Swiggy linked. Your account is connected.", "success");
    } else {
      toast("Swiggy connection failed. Try again from Profile.", "error");
    }

    params.delete("swiggy");
    const search = params.toString();
    navigate(
      {
        pathname: location.pathname,
        search: search ? `?${search}` : "",
        hash: location.hash,
      },
      { replace: true },
    );
  }, [location.hash, location.pathname, location.search, navigate]);

  return null;
}
