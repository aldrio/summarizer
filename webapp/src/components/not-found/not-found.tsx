import { Link } from "@tanstack/react-router";
import { TbArrowLeft } from "react-icons/tb";

import { Logo } from "../logo/logo";

export function NotFound() {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center gap-6 px-4 text-center">
      <Logo />
      <h1 className="text-3xl font-bold">Page not found</h1>
      <p className="text-slate-500">There's nothing at this address.</p>
      <Link
        to="/"
        className="p-2 px-4 font-medium rounded-md shadow-md bg-primary-700 hover:bg-primary-800 active:bg-primary-900 text-white flex flex-row items-center gap-2"
      >
        <TbArrowLeft />
        <span>Go to the home page</span>
      </Link>
    </div>
  );
}
