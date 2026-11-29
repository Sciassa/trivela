/* Synthetic fixtures for engine tests only (never shipped as content). */
import { emptyPackItems, type EntityRecord, type InstanceMeta, type Packs } from "@trivela/protocol";
import { buildIndex } from "@trivela/matcher";
import type { EngineCtx } from "./types";

export const SURNAMES = [
  "Abete", "Betulla", "Cedro", "Faggio", "Gelso", "Larice", "Mirto", "Quercia", "Rovere", "Salice",
  "Ulivo", "Visciolo", "Zagara", "Carpino", "Ontano", "Platano", "Tamerice", "Ginepro", "Corbezzolo", "Sughera",
];

export const people: EntityRecord[] = SURNAMES.map((s, i) => ({ id: `p${i}`, kind: "person", name: `Mario ${s}`, family: s, aliases: [], fame: 60 }));
export const P = (i: number) => ({ id: `p${i}`, name: `Mario ${SURNAMES[i]}` });

let seq = 0;
export function meta(over: Partial<InstanceMeta> = {}): InstanceMeta {
  seq += 1;
  return {
    id: `i${seq}`,
    generator: `gen${seq % 3}`,
    yearMin: 2015,
    yearMax: 2015,
    difficulty: 2,
    fame: 10,
    entities: [],
    sources: [{ family: "a", label: "A", url: "https://a.example" }],
    script: "copione",
    ...over,
  };
}

export function makePacks(): Packs {
  const items = emptyPackItems();
  for (let k = 0; k < 20; k++) {
    items.tiro_secco.push({ ...meta({ yearMin: 2005 + k, yearMax: 2005 + k }), question: `Q${k}`, options: ["a", "b", "c", "d"], correct: 1, archetype: 1 });
    items.maglia.push({ ...meta({ yearMin: 2010 + k, entities: [`tm:p:${k}`] }), player: P(k).name, team: "Juventus", season: "Serie A 2015/16", question: "Che numero?", answer: { kind: "number", value: 10 + k, display: String(10 + k) } });
  }
  // L'Incrocio: four Serie A clubs for the even players, four Premier League clubs for the odd ones, a nationality,
  // a coach and an achievement for everybody (SPEC §4.18)
  items.incrocio.push({
    ...meta({ generator: "incrocio", id: "universe" }),
    leagues: ["IT1", "GB1", "ES1", "L1", "FR1"],
    criteria: [
      ...["A", "B", "C", "D"].map((x) => ({ id: `club:${x}`, kind: "club" as const, label: `Club ${x}`, league: "IT1" })),
      ...["E", "F", "G", "H"].map((x) => ({ id: `club:${x}`, kind: "club" as const, label: `Club ${x}`, league: "GB1" })),
      { id: "nat:Italy", kind: "nat" as const, label: "Italia", flag: "it" },
      { id: "coach:X", kind: "coach" as const, label: "Allenato da X" },
      { id: "flag:wc", kind: "flag" as const, label: "In gol ai Mondiali" },
    ],
    players: Array.from({ length: 20 }, (_, k) => [P(k).id, P(k).name, k % 2 ? 2 : 1, 1, [...(k % 2 ? [4, 5, 6, 7] : [0, 1, 2, 3]), 8, 9, 10]] as [string, string, number, number, number[]]),
  });
  for (let k = 0; k < 6; k++) {
    items.mercato.push({ ...meta(), clues: ["10 mln €", "Estate 2015", "Attaccante", "Italia", "Dal Cedro FC", "Alla Juventus"], answer: { kind: "entity", ids: [P(k).id], display: P(k).name } });
    items.giramondo.push({ ...meta({ activeYears: [2020] }), clues: ["c1", "c2", "c3", "c4", "c5"], answer: { kind: "entity", ids: [P(k).id], display: P(k).name } });
    items.figurina.push({
      ...meta({ activeYears: [2021], entities: ["comp:IT1", `tm:p:${k}`], sources: [{ family: "transfermarkt", label: `Transfermarkt: ${P(k).name}`, url: "https://a.example" }] }),
      clues: ["Ruolo: Attaccante", "Nazionalità: Italia", "Anno di nascita: 1990", "Squadra: Juventus (Serie A 2015/16)"],
      frames: [0, 1, 2, 3].map((f) => `photos/f${k}${f}.png`),
      flag: "it",
      answer: { kind: "entity", ids: [P(k).id], display: P(k).name },
      card: { id: P(k).id, name: P(k).name, nat: "Italia", flag: "it", club: "Juventus", role: "Attaccante", season: "2015/16", competition: "Serie A", stats: { presenze: 30, gol: 20, assist: 5 }, style: "classica", photo: `photos/r${k}.png`, credit: "Foto: autore · CC BY-SA 4.0" },
    });
    for (const variant of ["notext", "blur", "silhouette"] as const)
      items.stemma.push({
        ...meta({ generator: `stemma_${variant}`, entities: ["comp:IT1", `tm:c:${k}`] }),
        question: "Di quale squadra è questo stemma?",
        variant,
        image: `crests/v${k}${variant}.png`,
        original: `crests/o${k}.png`,
        team: `Club ${k}`,
        credit: `«Club ${k}.svg», autore, CC0`,
        options: [`Club ${k}`, "Altra A", "Altra B", "Altra C"],
        correct: 0,
      });
    items.bandiere.push({
      ...meta({ yearMin: 2016 }),
      title: "Inter-Juventus 1-0",
      date: "1 gennaio 2016",
      competition: "Serie A 2015/16",
      season: "2015/16",
      league: "in Serie A",
      formation: "4-3-3",
      team: "Juventus",
      players: Array.from({ length: 11 }, (_, j) => ({ ...P(j), nat: "Italia", flag: j % 2 ? "it" : "fr", x: 0.5, y: j / 11 })),
      options: ["Juventus", "Inter", "Milan", "Roma"],
      correct: 0,
    });
    items.testa_a_testa.push({
      ...meta(),
      title: "Gol in Serie A",
      definition: "def",
      unit: "gol",
      // up, down, up, down, up, down
      chain: [10, 20, 5, 30, 15, 40, 25].map((value, j) => ({ ...P((k + j) % 20), value, label: `${value} gol` })),
    });
    items.decina.push({ ...meta(), title: "Insieme", description: "d", members: Array.from({ length: 15 }, (_, i) => P(i)) });
    items.asta.push({ ...meta(), title: "Asta", description: "d", members: Array.from({ length: 12 }, (_, i) => P(i)) });
    items.dischetto.push({
      ...meta(),
      title: "Top",
      definition: "def",
      unit: "gol",
      hint: "Il 1° ha 50 gol, il 10° ne ha 20.",
      ranking: [
        ...Array.from({ length: 9 }, (_, i) => ({ rank: i + 1, ...P(i), value: 50 - i })),
        { rank: 10, ...P(9), value: 20 },
        { rank: 10, ...P(10), value: 20 },
      ],
    });
    items.formazione.push({
      ...meta(),
      title: "A-B",
      date: "2015-01-01",
      competition: "Serie A",
      teams: [0, 1].map((t) => ({
        id: `t${t}`,
        name: `T${t}`,
        formation: "4-4-2",
        players: Array.from({ length: 11 }, (_, i) => ({ ...P((i + t * 9) % 20), x: 0.5, y: 0.5, hidden: i < 5 })),
      })) as never,
    });
  }
  return { manifest: { version: "test", generatedAt: "", snapshot: "", counts: {}, sources: [] }, items, entities: people };
}

export function makeCtx(packs: Packs): EngineCtx {
  return { index: buildIndex(packs.entities) };
}
