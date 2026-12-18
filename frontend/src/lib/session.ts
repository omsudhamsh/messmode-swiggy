/** Where a user should land after sign-in or when onboarding is unfinished. */
export function onboardingRouteFor(nextStep: string): string {
  switch (nextStep) {
    case "college":
      return "/onboarding/college";
    case "hostel":
      return "/onboarding/hostel";
    case "dislikes":
      return "/onboarding/dislikes";
    case "budget":
      return "/onboarding/budget";
    default:
      return "/";
  }
}

export function postLoginRoute(session: {
  onboarded: boolean;
  next_step: string;
  user?: { role: string };
}): string {
  if (session.user?.role === "rep" || session.user?.role === "admin") return "/rep";
  if (!session.onboarded) return onboardingRouteFor(session.next_step);
  return "/";
}
