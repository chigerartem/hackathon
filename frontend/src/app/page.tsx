import { redirect } from "next/navigation";

// The proxy sends signed-in visitors to /app; everyone else lands on sign-in.
export default function Home() {
  redirect("/login");
}
