import  { type SummarizeResponse } from "./queries/summarize";
import procrastinator from "./routes/examples/procrastinator.jpg";
import interpreters from "./routes/examples/interpreters.jpg";
import archeology from "./routes/examples/archeology.jpg";

export interface Sample {
  thumbnail: string;
  /** Where the saved summary came from, shown to the user */
  note: string;
  summary: SummarizeResponse;
}

const VIDEO_NOTE =
  "Saved summary, written ahead of time by Claude from the video's captions.";

/**
 * The home page samples. Their summaries are saved here because AP
 * refuses automated access and YouTube doesn't work reliably from our server.
 */
export const samples: Sample[] = [
  {
    thumbnail: procrastinator,
    note: VIDEO_NOTE,
    summary: {
      type: "video",
      url: "https://www.youtube.com/watch?v=arj7oStGLkU",
      icon: "https://www.youtube.com/favicon.ico",
      title: "Inside the Mind of a Master Procrastinator | Tim Urban | TED",
      summary: [
        {
          start: 83,
          end: 126,
          text: "Tim Urban had a year to write his senior thesis. He kept revising the plan as the months slipped by, then wrote all 90 pages in the last three days.",
        },
        {
          start: 234,
          end: 260,
          text: "He jokes that every brain has a Rational Decision-Maker at the wheel, but a procrastinator's brain also has an Instant Gratification Monkey that keeps grabbing it.",
        },
        {
          start: 307,
          end: 325,
          text: "The Monkey lives only in the present and cares about what is easy and fun. That suits an animal, but not a person with long-term plans.",
        },
        {
          start: 403,
          end: 426,
          text: "Giving in leads to the Dark Playground: leisure at the wrong time, spoiled by guilt and dread because it wasn't earned.",
        },
        {
          start: 454,
          end: 473,
          text: "What saves procrastinators is the Panic Monster. It wakes when a deadline or public embarrassment gets close, and it is the one thing the Monkey fears.",
        },
        {
          start: 653,
          end: 670,
          text: "Deadlines keep the damage short-term, because sooner or later the Panic Monster steps in.",
        },
        {
          start: 670,
          end: 720,
          text: "Many important things have no deadline: starting a creative career, health, family, relationships. Nothing sounds the alarm, so the delay can go on forever.",
        },
        {
          start: 731,
          end: 756,
          text: "This quieter kind of procrastination causes lasting unhappiness, because people feel like onlookers in their own lives and never start on their dreams.",
        },
        {
          start: 784,
          end: 823,
          text: "He ends with a calendar that has one box for each week of a 90-year life. There aren't many boxes, so he asks everyone to notice what they are putting off and start soon.",
        },
      ],
    },
  },
  {
    thumbnail: interpreters,
    note: VIDEO_NOTE,
    summary: {
      type: "video",
      url: "https://www.youtube.com/watch?v=0lbFEMqO_gg",
      icon: "https://www.youtube.com/favicon.ico",
      title: "How the UN Translates Everything in Real-Time",
      summary: [
        {
          start: 28,
          end: 44,
          text: "The UN has six official languages: Arabic, English, French, Mandarin Chinese, Russian, and Spanish. Everything said in a General Assembly meeting is available in all six.",
        },
        {
          start: 60,
          end: 84,
          text: "Each seat has an earpiece and buttons for choosing a language. The voices come from interpreters in labeled booths that overlook the room.",
        },
        {
          start: 97,
          end: 118,
          text: "Every booth has at least two interpreters, and they work into the language they know best.",
        },
        {
          start: 152,
          end: 183,
          text: "When nobody in a booth knows the speaker's language, the UN uses a relay. One booth interprets into a shared language such as English, and the other works from that.",
        },
        {
          start: 238,
          end: 251,
          text: "Speakers of any other language bring their own interpreter into one of the six, and UN staff handle the other five.",
        },
        {
          start: 251,
          end: 275,
          text: "The jobs are hard to get. There are about 120 full-time staff, and exams for each language combination come around roughly every three years.",
        },
        {
          start: 327,
          end: 355,
          text: "Interpreters prepare by studying the topic, its jargon, and any documents or speeches shared in advance.",
        },
        {
          start: 355,
          end: 375,
          text: "They have to stay just far enough behind the speaker to understand the whole thought, but not so far that they forget it.",
        },
        {
          start: 398,
          end: 415,
          text: "The work is so tiring that interpreters swap every 20 to 30 minutes and cover only seven or eight three-hour meetings a week.",
        },
      ],
    },
  },
  {
    thumbnail: archeology,
    note: "Saved summary, written ahead of time by Claude. AP doesn't let automated tools read its articles, so this is based on other reports about the same discovery.",
    summary: {
      type: "article",
      url: "https://apnews.com/article/greece-crete-archaeology-airport-minoan-e1bca3960994b42ef2ec30676a2ae188",
      icon: "https://apnews.com/favicon.ico",
      title: "4,000-year-old Greek hilltop site mystifies archaeologists",
      image: archeology,
      summary: [
        [
          "Work on a new airport for the Greek island of Crete has uncovered a large, round stone building left by the Minoans.",
          "It sits on top of Papoura Hill, near the town of Kastelli, where a radar system for the airport was going to be built.",
          "The structure is about 48 meters across and is made of eight stone rings around a circular center, with small linked spaces that give it an almost maze-like plan.",
          "It was mainly used between about 2000 and 1700 BC.",
        ],
        [
          "Nobody is sure what it was for.",
          "Large amounts of animal bones suggest that people gathered there for ceremonies with food, wine, and offerings, rather than living in it.",
          "Archaeologists know of nothing quite like it on Crete.",
          "Greece's culture ministry says the site will be studied and protected, and that another place will be found for the radar.",
        ],
      ],
    },
  },
];

/** Identifies a page no matter how its link is written */
function pageKey(link: string) {
  const url = new URL(link);
  const host = url.hostname.replace(/^(www|m)\./, "");
  if (host === "youtu.be") {
    return `youtube:${url.pathname.slice(1)}`;
  }
  if (host === "youtube.com" && url.searchParams.has("v")) {
    return `youtube:${url.searchParams.get("v")}`;
  }
  return host + url.pathname.replace(/\/$/, "");
}

export function findSample(url: string): Sample | undefined {
  const key = pageKey(url);
  return samples.find((sample) => pageKey(sample.summary.url) === key);
}
