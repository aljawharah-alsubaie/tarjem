"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { getToken } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function Home() {
  const router = useRouter();
  const { t } = useI18n();

  useEffect(() => {
    router.replace(getToken() ? "/jobs" : "/login");
  }, [router]);

  return <p className="muted">{t("loading")}</p>;
}
