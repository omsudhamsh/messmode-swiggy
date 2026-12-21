import { ClerkProvider } from "@clerk/react";
import type { ReactNode } from "react";

import { ClerkSessionBridge } from "./ClerkSessionBridge";

export default function ClerkRoot({
  publishableKey,
  children,
}: {
  publishableKey: string;
  children: ReactNode;
}) {
  return (
    <ClerkProvider publishableKey={publishableKey}>
      <ClerkSessionBridge>{children}</ClerkSessionBridge>
    </ClerkProvider>
  );
}
