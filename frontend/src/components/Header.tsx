"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { getToken, setToken } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function Header() {
  const router = useRouter();
  const pathname = usePathname();
  const { t, locale, setLocale } = useI18n();
  const [loggedIn, setLoggedIn] = useState(false);

  useEffect(() => {
    // Re-check on every page change (e.g. right after logging in).
    setLoggedIn(Boolean(getToken()));
  }, [pathname]);

  function logout() {
    setToken(null);
    setLoggedIn(false);
    router.push("/login");
  }

  return (
    <header className="header">
      <div className="header-inner">
        <Link href="/jobs" className="brand">
          {t("brand")}
          <span>.</span>
        </Link>
        <div className="row">
          <button
            className="button secondary"
            onClick={() => setLocale(locale === "ar" ? "en" : "ar")}
            lang={locale === "ar" ? "en" : "ar"}
          >
            {t("switchLanguage")}
          </button>
          {loggedIn ? (
            <>
              <Link href="/jobs" className="button secondary">
                {t("myRecordings")}
              </Link>
              <button className="button secondary" onClick={logout}>
                {t("logout")}
              </button>
            </>
          ) : (
            <Link href="/login" className="button secondary">
              {t("login")}
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
