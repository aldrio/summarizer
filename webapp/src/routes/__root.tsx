import React, { Suspense } from "react";
import { type QueryClient } from "@tanstack/react-query";
import {
  createRootRouteWithContext,
  Outlet,
  ScrollRestoration,
} from "@tanstack/react-router";

import { NotFound } from "../components/not-found/not-found";

export const Route = createRootRouteWithContext<{
  queryClient: QueryClient;
}>()({
  notFoundComponent: NotFound,
  component: () => (
    <>
      {/* New pages open at the top. Going back returns to where you were. */}
      <ScrollRestoration />
      <Outlet />
      <Suspense>
        <Devtools />
      </Suspense>
    </>
  ),
});

const Devtools = !import.meta.env.DEV
  ? () => null
  : React.lazy(() =>
      import("@tanstack/router-devtools").then((res) => ({
        default: res.TanStackRouterDevtools,
      })),
    );
