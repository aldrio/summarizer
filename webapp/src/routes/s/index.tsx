import { createFileRoute } from "@tanstack/react-router";

import { NotFound } from "../../components/not-found/not-found";

export const Route = createFileRoute("/s/")({
  component: NotFound,
});
