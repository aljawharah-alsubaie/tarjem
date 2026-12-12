"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { getToken, setToken } from "@/lib/api";

export default function Header() {
  const router = useRouter();
  const pathname = usePathname();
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
          ترجِم<span>.</span>
        </Link>
        {loggedIn ? (
          <div className="row">
            <Link href="/jobs" className="button secondary">
              تسجيلاتي
            </Link>
            <button className="button secondary" onClick={logout}>
              تسجيل الخروج
            </button>
          </div>
        ) : (
          <Link href="/login" className="button secondary">
            تسجيل الدخول
          </Link>
        )}
      </div>
    </header>
  );
}
