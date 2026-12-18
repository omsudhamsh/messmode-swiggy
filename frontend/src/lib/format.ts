export function inr(amount: number): string {
  return `₹${amount.toLocaleString("en-IN")}`;
}

export type Rank = "cheapest" | "fastest" | "best_value" | string;

export function rankLabel(rank: Rank): string {
  switch (rank) {
    case "cheapest":
      return "Cheapest";
    case "fastest":
      return "Fastest";
    case "best_value":
      return "Best value";
    default:
      return rank.replace(/_/g, " ");
  }
}

export function rankHint(rank: Rank): string {
  switch (rank) {
    case "cheapest":
      return "Lowest price that still makes it in time";
    case "fastest":
      return "Reaches you soonest";
    case "best_value":
      return "Best rating, price and ETA combo";
    default:
      return "";
  }
}

export function dietLabel(diet: string): string {
  switch (diet) {
    case "veg":
      return "Veg only";
    case "nonveg":
      return "Non-veg";
    default:
      return "Any diet";
  }
}

export function providerLabel(provider: string): string {
  return provider === "swiggy" ? "Swiggy" : "Demo menu";
}

export function channelLabel(channel: string): string {
  switch (channel) {
    case "push":
      return "Push";
    case "email":
      return "Email";
    case "inapp":
      return "In-app";
    default:
      return channel;
  }
}

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "MM";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function firstName(name: string): string {
  return name.trim().split(/\s+/)[0] || "there";
}

export function roleLabel(role: string): string {
  switch (role) {
    case "rep":
      return "Mess rep";
    case "admin":
      return "Pilot admin";
    default:
      return "Student";
  }
}

export function pluralize(count: number, singular: string, plural?: string): string {
  return `${count} ${count === 1 ? singular : (plural ?? `${singular}s`)}`;
}
