import { useEffect, useState } from "react";
import {
  createFileRoute,
  Link,
  notFound,
  useLocation,
  useRouter,
} from "@tanstack/react-router";
import { useSuspenseQuery } from "@tanstack/react-query";
import { HashLoader } from "react-spinners";
import {
  TbArrowLeft,
  TbBrandYoutube,
  TbExclamationCircle,
  TbRefresh,
} from "react-icons/tb";

import { summarizeOptions } from "../../../queries/summarize";
import { ApiError, waitForApi } from "../../../queries/common";
import { isValidUrl, normalizeUrl } from "../../../utils/normalize";
import { ArticleSummary } from "../../../components/summary/article";
import { VideoSummary } from "../../../components/summary/video";

export const Route = createFileRoute("/s/_layout/$")({
  component: SummarizedRoute,
  pendingComponent: SummarizedRoutePending,
  loaderDeps: ({ search }) => ({ search }),
  loader: ({
    context,
    params: { _splat: url },
    deps: { search },
    location,
  }) => {
    if (!url) {
      throw notFound();
    }
    if (!isValidUrl(url)) {
      throw new Error("That doesn't look like a link.");
    }

    // rebuild the requested url from params and search
    const fullUrl = new URL(normalizeUrl(url));
    fullUrl.search = new URLSearchParams(search).toString();
    fullUrl.hash = location.hash;
    return context.queryClient.ensureQueryData(summarizeOptions(fullUrl.href));
  },
  errorComponent: SummarizedRouteError,
});

function SummarizedRoute() {
  const { _splat: url } = Route.useParams();
  const fullUrl = new URL(normalizeUrl(url));
  fullUrl.search = new URLSearchParams(Route.useLoaderDeps().search).toString();
  fullUrl.hash = useLocation().hash;
  const { data: summary } = useSuspenseQuery(summarizeOptions(fullUrl.href));

  return (
    <div className="w-full h-full-screen flex flex-col items-center pb-8">
      {summary.type === "article" && <ArticleSummary summary={summary} />}
      {summary.type === "video" && <VideoSummary summary={summary} />}

      <div className="my-16">
        <Link
          to="/"
          className="p-2 px-4 font-medium rounded-md shadow-md bg-green bg-primary-700 hover:bg-primary-800 active:bg-primary-900 text-white flex flex-row items-center gap-2"
        >
          <TbArrowLeft />
          <span>Summarize another</span>
        </Link>
      </div>
    </div>
  );
}

function SummarizedRouteError({ error }: { error: Error }) {
  const router = useRouter();

  if (error instanceof ApiError && error.code === "youtube_blocked") {
    return <YoutubeBlockedNotice message={error.message} />;
  }

  return (
    <div className="flex flex-col items-center gap-4 pt-16 px-4 text-center">
      <TbExclamationCircle className="text-red-500 text-4xl" />
      <span className="text-red-500 italic max-w-xl">
        Uh oh! {error.message}
      </span>
      <div className="my-16 flex flex-row gap-4">
        <button
          onClick={() => router.invalidate()}
          className="p-2 px-4 font-medium rounded-md shadow-md bg-white hover:bg-slate-100 text-primary-800 flex flex-row items-center gap-2"
        >
          <TbRefresh />
          <span>Try again</span>
        </button>
        <Link
          to="/"
          className="p-2 px-4 font-medium rounded-md shadow-md bg-green bg-primary-700 hover:bg-primary-800 active:bg-primary-900 text-white flex flex-row items-center gap-2"
        >
          <TbArrowLeft />
          <span>Try another</span>
        </Link>
      </div>
    </div>
  );
}

function YoutubeBlockedNotice({ message }: { message: string }) {
  return (
    <div className="flex flex-col items-center gap-4 pt-16 px-4 text-center">
      <TbBrandYoutube className="text-slate-400 text-5xl" />
      <h1 className="text-2xl font-bold">YouTube summaries are unavailable</h1>
      <p className="text-slate-600 max-w-md">{message}</p>
      <p className="text-slate-600 max-w-md">
        You can still summarize articles, or open the saved samples on the home
        page.
      </p>
      <Link
        to="/"
        className="my-12 p-2 px-4 font-medium rounded-md shadow-md bg-primary-700 hover:bg-primary-800 active:bg-primary-900 text-white flex flex-row items-center gap-2"
      >
        <TbArrowLeft />
        <span>Go to the home page</span>
      </Link>
    </div>
  );
}

// How long the API can stay silent before we say it's asleep
const ASLEEP_AFTER = 2_000;

function SummarizedRoutePending() {
  const [isWaking, setIsWaking] = useState(false);

  useEffect(() => {
    const timeout = setTimeout(() => setIsWaking(true), ASLEEP_AFTER);
    const finish = () => {
      clearTimeout(timeout);
      setIsWaking(false);
    };
    waitForApi().then(finish, finish);
    return () => clearTimeout(timeout);
  }, []);

  return (
    <div className="min-h-[200px] flex flex-col gap-8 items-center justify-center px-4 text-center">
      <HashLoader color="rgb(152 156 188)" />
      <span className="text-slate-500 italic max-w-md" role="status">
        {isWaking
          ? "Waking up the server. It sleeps when nobody is using it, so the first summary can take a few minutes."
          : "Summarizing content. This can take a minute."}
      </span>
    </div>
  );
}
