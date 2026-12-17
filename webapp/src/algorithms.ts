export const ALGORITHMS = [
  { key: "lsa", label: "LSA" },
  { key: "tf_idf", label: "TF-IDF" },
];

export const ALGORITHM_STORAGE_KEY = "algorithm";
export const DEFAULT_ALGORITHM = "lsa";

/**
 * Returns the algorithm if we offer it, or the default. Returning visitors may
 * have one saved that is gone, such as "llm".
 */
export function knownAlgorithm(algorithm: unknown): string {
  return (
    ALGORITHMS.find(({ key }) => key === algorithm)?.key ?? DEFAULT_ALGORITHM
  );
}

export function savedAlgorithm(): string {
  try {
    const saved = localStorage.getItem(ALGORITHM_STORAGE_KEY);
    return knownAlgorithm(saved && JSON.parse(saved));
  } catch (error) {
    return DEFAULT_ALGORITHM;
  }
}
