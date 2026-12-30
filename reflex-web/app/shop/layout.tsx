"use client";

import { useEffect, useState } from "react";
import { ShopChrome } from "@/components/ShopChrome";

export default function ShopLayout({ children }: { children: React.ReactNode }) {
  const [embed, setEmbed] = useState(false);
  useEffect(() => {
    setEmbed(new URLSearchParams(window.location.search).has("embed"));
  }, []);
  return (
    <div>
      {embed ? null : <ShopChrome />}
      {children}
    </div>
  );
}
