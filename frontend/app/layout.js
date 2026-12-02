import "./globals.css";
export const metadata = { title: "JSON Extractor", description: "Unstructured text to validated JSON" };
export default function RootLayout({ children }) {
  return (<html lang="en"><body>{children}</body></html>);
}
