import "./globals.css";
export const metadata = { title: "Twiggy Genie", description: "AI food ordering" };
export default function Layout({ children }) {
  return <html lang="en"><body>{children}</body></html>;
}
