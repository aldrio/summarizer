import { queryOptions } from "@tanstack/react-query";

import { savedAlgorithm } from "../algorithms";
import { findSample } from "../samples";

import { apiFetch, waitForApi } from "./common";

const SUMMARIZE_TIMEOUT = 150_000;

export interface SummarizationCommon {
  url: string;
  icon: string;
  title: string;
  // Saved samples have none of these
  algorithm?: string;
  reductionRatio?: number;
  truncated?: boolean;
}

export interface VideoSummarization extends SummarizationCommon {
  type: "video";
  summary: {
    start: number;
    end: number;
    text: string;
  }[];
  goodSubtitles?: boolean;
}

export interface ArticleSummarization extends SummarizationCommon {
  type: "article";
  image: string | null;
  summary: string[][];
}

/**
 * Possible responses from the summarization API
 */
export type SummarizeResponse = VideoSummarization | ArticleSummarization;

export function summarizeOptions(url: string) {
  const algorithm = savedAlgorithm();
  return queryOptions({
    queryKey: ["summarization", url, algorithm],
    // The server is small and limits visitors, so repeat only when asked
    retry: false,
    staleTime: Infinity,
    queryFn: async () => {
      const sample = findSample(url);
      if (sample) {
        return sample.summary;
      }

      await waitForApi();
      return apiFetch<SummarizeResponse>(
        "summarize?" + new URLSearchParams({ url, algorithm }).toString(),
        { signal: AbortSignal.timeout(SUMMARIZE_TIMEOUT) }
      );
    },
  });
}
