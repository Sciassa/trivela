<!-- generato da `python -m trivela_data.global_history report`: non modificare a mano -->

# Identità dei club

Due società non si sommano mai da sole. Si distinguono quattro cose: la **società** (chi era iscritto quell'anno), la **continuità sportiva** documentata, la **tradizione** condivisa (tifosi, colori, città) e il **criterio della competizione** (a chi la lega attribuisce i titoli). Il magazzino registra la prima; le altre sono relazioni fra società (`rel` in `census_clubs.json`, colonna `relations` del censimento) e si usano solo in viste che lo dichiarano. Ogni attribuzione è reversibile: basta cambiare una riga di `data/history/club_spells.csv` e ricostruire.

## Stato

| Caso | Decisi | Aperti |
|---|---|---|
| società distinta, con un'erede | 41 | 0 |
| stessa società, due elementi | 10 | 0 |
| errore di una fonte | 2 | 0 |
| partite prima della fondazione dichiarata | 2 | 51 |
| partite dopo la cessazione dichiarata | 3 | 8 |
| senza elemento Wikidata | 0 | 13 |
| abbinato per nome nella stagione | 0 | 102 |

## Decisioni prese a mano

| Elemento delle fonti | Club di quelle stagioni | Dal | Al | Relazione | Motivo |
|---|---|---|---|---|---|
| Accrington Stanley | Accrington F.C. | 0 | 1892 | errore di una fonte | la classifica perpetua italiana scrive Accrington Stanley per l'Accrington FC (1888–1893): stesse 122 partite delle cinque stagioni |
| Málaga | UD Las Palmas | 1964 | 1964 | errore di una fonte | la griglia della voce inglese scrive Málaga sulla riga del Las Palmas (LPA); classifica della stessa voce e due classifiche perpetue danno il Las Palmas |
| Mérida | CP Mérida | 0 | 9999 | stessa società, due elementi | due elementi di Wikidata per il CP Mérida (1912–2000) |
| Reipas Lahti | Reipas Lahti | 0 | 9999 | stessa società, due elementi | due elementi di Wikidata per il Reipas Lahti |
| Valur Reykjavík | Valur Reykjavík | 0 | 9999 | stessa società, due elementi | due elementi di Wikidata per il Valur |
| Q1781643 | Béziers | 0 | 9999 | stessa società, due elementi | due elementi di Wikidata per l'AS Béziers in Division 1 nel 1957/58 |
| Spartak Vladikavkaz | Spartak Vladikavkaz | 0 | 9999 | stessa società, due elementi | due elementi di Wikidata per l'Alania |
| Erzgebirge Aue | FC Erzgebirge Aue | 0 | 9999 | stessa società, due elementi | due elementi di Wikidata per l'Erzgebirge Aue |
| Fenerbahçe | Fenerbahce | 0 | 9999 | stessa società, due elementi | polisportiva e squadra di calcio del Fenerbahçe |
| Panathanaikos | Panathinaikos Athlitikos Omilos | 0 | 9999 | stessa società, due elementi | polisportiva e squadra di calcio del Panathinaikos |
| Dynamo Moscow | FK Dinamo Moskva | 0 | 9999 | stessa società, due elementi | polisportiva e squadra di calcio della Dinamo Mosca |
| Strømsgodset | Strømsgodset IF | 0 | 9999 | stessa società, due elementi | polisportiva e squadra di calcio dello Strømsgodset |
| SC Paderborn 07 | 1. FC Paderborn | 1969 | 1984 | società distinta, con un'erede | 1. FC Paderborn fino alla fusione del 1985 |
| Cesena FC | A.C. Cesena | 1940 | 2017 | società distinta, con un'erede | AC Cesena (1940–2018), poi nuova società |
| ESTAC Troyes | Troyes-Savinienne | 1900 | 1966 | società distinta, con un'erede | AS Troyes-Savinienne |
| Dukla Prag | Dukla Praha | 1948 | 1996 | società distinta, con un'erede | ATK, poi Dukla Praga (1948–1996); l'attuale FK Dukla è del 1998 |
| Accrington Stanley | Accrington F.C. | 1876 | 1895 | società distinta, con un'erede | Accrington F.C., fondatore della Football League; nessuna continuità con lo Stanley |
| Accrington Stanley | Accrington Stanley | 1891 | 1966 | società distinta, con un'erede | Accrington Stanley (1891–1966); il club attuale è del 1968 |
| FC Viktoria 1889 Berlin | Viktoria 89 Berlin | 1889 | 2012 | società distinta, con un'erede | BFC Viktoria 1889 fino alla fusione del 2013 |
| Burgos CF | Burgos | 1922 | 1982 | società distinta, con un'erede | Burgos CF 1936–1983; l'attuale Burgos CF nasce dopo |
| CD Badajoz | C. D. Badajoz | 1905 | 2011 | società distinta, con un'erede | CD Badajoz (1905) sciolto nel 2012; CD 1905 Badajoz nuova società |
| Málaga CF | Málaga | 1904 | 1991 | società distinta, con un'erede | CD Málaga sciolto nel 1992; il Málaga CF (ex Atlético Malagueño) ne prende il posto |
| FC Ingolstadt 04 | ESV Ingolstadt-Ringsee | 1919 | 2003 | società distinta, con un'erede | ESV Ingolstadt fino alla fusione del 2004 |
| AS Nancy-Lorraine | FC Nancy | 1901 | 1966 | società distinta, con un'erede | FC Nancy (1901–1968); l'AS Nancy-Lorraine nasce nel 1967 |
| SS Juve Stabia | Stabiese | 1919 | 1928 | società distinta, con un'erede | FC Stabiese (1907), iscritta ai campionati degli anni Venti; la SS Juve Stabia è di dopo |
| FC Halifax Town | Halifax Town | 1911 | 2007 | società distinta, con un'erede | Halifax Town AFC (1911–2008); FC Halifax Town nuova società |
| King's Lynn Town | King's Lynn | 1879 | 2009 | società distinta, con un'erede | King's Lynn FC (1879–2009) |
| 1.FC Köln | Kolner BC 01 | 1901 | 1926 | società distinta, con un'erede | Kölner BC 01, una delle due società che nel 1948 formano l'1. FC Köln |
| Olympique Lyon | Lyon OU | 1899 | 1949 | società distinta, con un'erede | Lyon Olympique Universitaire; l'Olympique Lyonnais nasce nel 1950 |
| FC Ingolstadt 04 | MTV Ingolstadt | 1881 | 2003 | società distinta, con un'erede | MTV Ingolstadt fino alla fusione del 2004 |
| NS Mura | Mura 05 | 2005 | 2012 | società distinta, con un'erede | ND Mura 05 (2005–2013) |
| LOSC Lille | Olympique Lillois | 1902 | 1942 | società distinta, con un'erede | Olympique Lillois fino alla fusione da cui nasce il LOSC (1944) |
| AEK Larnaca | Pezoporikos Larnaca | 1927 | 1993 | società distinta, con un'erede | Pezoporikos Larnaca fino alla fusione del 1994 |
| Karlsruher SC | FC Phönix Karlsruhe | 1894 | 1951 | società distinta, con un'erede | Phönix Karlsruhe, che nel 1952 forma il Karlsruher SC |
| FC Viktoria Köln | Preußen Dellbrück | 1912 | 1956 | società distinta, con un'erede | Preußen Dellbrück fino al 1957 |
| Randers FC | Randers Freja | 1898 | 2002 | società distinta, con un'erede | Randers Freja fino alla nascita del Randers FC (2003) |
| Nîmes Olympique | SC nîmois | 1901 | 1936 | società distinta, con un'erede | SC Nîmes fino al 1937, poi Nîmes Olympique |
| FC Viktoria Köln | Sport-Club Viktoria Köln 1904 | 1957 | 1993 | società distinta, con un'erede | SC Viktoria Köln (1957–1994) |
| FC Viktoria Köln | Q2205310 | 1994 | 2009 | società distinta, con un'erede | SCB Viktoria Köln (1994–2010) |
| AD Ceuta FC | Ceuta Sport | 1932 | 1955 | società distinta, con un'erede | SD Ceuta fino al 1956, poi Atlético de Ceuta |
| Union Solingen | SG Union Solingen | 1949 | 1989 | società distinta, con un'erede | SG Union Solingen (1949–1990) |
| 1.FC Köln | SpVgg Sulz 07 | 1901 | 1947 | società distinta, con un'erede | SpVgg Sülz 07, una delle due società che nel 1948 formano l'1. FC Köln |
| F91 Dudelange | FV Stadt Düdelingen | 1913 | 1990 | società distinta, con un'erede | Stade Dudelange fino alla fusione del 1991 |
| FC Toulouse | Toulouse | 1937 | 1966 | società distinta, con un'erede | Toulouse FC (1937–1967) ceduto al Red Star; il club attuale nasce nel 1970 |
| ESTAC Troyes | Troyes AF | 1967 | 1985 | società distinta, con un'erede | Troyes Aube Football (TAF); l'attuale ESTAC nasce nel 1986 |
| SC Paderborn 07 | TuS Schloß Neuhaus | 1973 | 1984 | società distinta, con un'erede | TuS Schloß Neuhaus fino alla fusione del 1985 |
| Sampierdarenese | Sampierdarenese | 1899 | 1926 | società distinta, con un'erede | UC Sampierdarenese (1899–1927), poi La Dominante e Liguria |
| Club Lleida Esportiu | Lérida | 1939 | 2010 | società distinta, con un'erede | UE Lleida sciolta nel 2011; Lleida Esportiu nuova società |
| 1.FC Lokomotive Leipzig | VfB Leipzig | 1893 | 1944 | società distinta, con un'erede | VfB Leipzig (1893–1945), primo campione tedesco |
| 1.FC Lokomotive Leipzig | VfB Leipzig | 1991 | 2003 | società distinta, con un'erede | VfB Leipzig (1991–2004), nome e società del periodo |
| Sampierdarenese | Sampierdarenese | 1930 | 1945 | società distinta, con un'erede | dal 1930 Foot Ball Club Liguria, poi AC Sampierdarenese e AC Liguria: un solo elemento per la società degli anni Trenta |
| Real Burgos | Burgos | 1922 | 1982 | società distinta, con un'erede | il Real Burgos nasce nel 1983 dalla seconda squadra del Burgos CF |
| Burgos CF | Real Burgos | 1990 | 1992 | società distinta, con un'erede | in Primera nel 1990–1993 c'è il Real Burgos |

## I casi aperti con più partite

Una data di fondazione diversa dalla prima partita non prova un errore: spesso Wikidata porta l'anno della fusione o della rifondazione. Sono casi da guardare uno per uno.

| Caso | Partite | Che cosa non torna |
|---|---|---|
| partite prima della fondazione dichiarata | 3264 | Torino FC: partite dal 1906, fondazione dichiarata 2005 |
| partite prima della fondazione dichiarata | 121 | Sportvg Feuerbach: partite dal 1932, fondazione dichiarata 1946 |
| partite prima della fondazione dichiarata | 112 | Sportfreunde Esslingen: partite dal 1932, fondazione dichiarata 1965 |
| partite prima della fondazione dichiarata | 110 | Rotherham United: partite dal 1883, fondazione dichiarata 1925 |
| partite prima della fondazione dichiarata | 77 | Dresdner SC: partite dal 1904, fondazione dichiarata 1990 |
| partite prima della fondazione dichiarata | 59 | HSV Groß Born: partite dal 1933, fondazione dichiarata 1943 |
| partite prima della fondazione dichiarata | 44 | FV Kassel: partite dal 1903, fondazione dichiarata 1998 |
| partite prima della fondazione dichiarata | 38 | VfTuR Feudenheim: partite dal 1941, fondazione dichiarata 1945 |
| partite prima della fondazione dichiarata | 30 | Valenzana: partite dal 1914, fondazione dichiarata 2012 |
| partite prima della fondazione dichiarata | 28 | SpVgg Amicitia Viernheim: partite dal 1935, fondazione dichiarata 2008 |
| partite prima della fondazione dichiarata | 26 | FC Metz: partite dal 1920, fondazione dichiarata 1932 |
| partite prima della fondazione dichiarata | 26 | Manchester City: partite dal 1890, fondazione dichiarata 1894 |
| partite prima della fondazione dichiarata | 26 | SG OrPo Chemnitz: partite dal 1931, fondazione dichiarata 1990 |
| partite prima della fondazione dichiarata | 26 | WKG BSG Neumeyer Nürnberg: partite dal 1932, fondazione dichiarata 1946 |
| partite prima della fondazione dichiarata | 23 | Saint-Louis Neuweg: partite dal 1923, fondazione dichiarata 1990 |
| partite prima della fondazione dichiarata | 22 | Stade Brestois 29: partite dal 1920, fondazione dichiarata 1950 |
| partite dopo la cessazione dichiarata | 17 | Calcio Padova: partite fino al 2025, cessazione dichiarata 2014 |
| partite prima della fondazione dichiarata | 17 | SG SS Straßburg: partite dal 1920, fondazione dichiarata 1940 |
| partite dopo la cessazione dichiarata | 15 | Fiumana: partite fino al 2005, cessazione dichiarata 1945 |
| partite prima della fondazione dichiarata | 15 | Rot-Weiss Frankfurt: partite dal 1932, fondazione dichiarata 1946 |
| partite dopo la cessazione dichiarata | 14 | FC Pro Vercelli 1892: partite fino al 2019, cessazione dichiarata 2010 |
| partite prima della fondazione dichiarata | 12 | Dijon FCO: partite dal 1922, fondazione dichiarata 1998 |
| partite prima della fondazione dichiarata | 12 | Getafe CF: partite dal 1971, fondazione dichiarata 1983 |
| partite prima della fondazione dichiarata | 12 | Limoges: partite dal 1920, fondazione dichiarata 1947 |
| partite prima della fondazione dichiarata | 12 | VfB Friedberg: partite dal 1932, fondazione dichiarata 1946 |
| partite dopo la cessazione dichiarata | 10 | Piacenza Calcio 1919: partite fino al 2020, cessazione dichiarata 2012 |
| partite prima della fondazione dichiarata | 10 | SGK Heidelberg: partite dal 1939, fondazione dichiarata 1945 |
| partite prima della fondazione dichiarata | 10 | SV 01 Chemnitz: partite dal 1944, fondazione dichiarata 1996 |
| partite dopo la cessazione dichiarata | 9 | Vicenza Calcio: partite fino al 2025, cessazione dichiarata 2018 |
| partite prima della fondazione dichiarata | 9 | Stade Reims: partite dal 1920, fondazione dichiarata 1931 |
| partite prima della fondazione dichiarata | 7 | 1.FC Union Berlin: partite dal 1919, fondazione dichiarata 1966 |
| partite prima della fondazione dichiarata | 7 | SV Waldkirch: partite dal 1939, fondazione dichiarata 1946 |
| partite prima della fondazione dichiarata | 6 | Xerez CD: partite dal 1942, fondazione dichiarata 1947 |
| partite prima della fondazione dichiarata | 4 | 1. Fußballclub Heidenheim 1846: partite dal 1974, fondazione dichiarata 2007 |
| partite prima della fondazione dichiarata | 4 | Real Unión Club: partite dal 1911, fondazione dichiarata 1915 |
| partite prima della fondazione dichiarata | 4 | SV Arminia Hannover: partite dal 1919, fondazione dichiarata 1946 |
| partite prima della fondazione dichiarata | 4 | Thonon Évian Grand Genève FC: partite dal 2003, fondazione dichiarata 2007 |
| partite prima della fondazione dichiarata | 3 | ASG Nocerina: partite dal 2012, fondazione dichiarata 2015 |
| partite prima della fondazione dichiarata | 3 | Clermont Foot 63: partite dal 1941, fondazione dichiarata 1984 |
| partite prima della fondazione dichiarata | 3 | Toulon: partite dal 1941, fondazione dichiarata 1944 |
