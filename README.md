# Mijn jaar op de kaart

*[English below](#my-year-on-the-map)*

Maak van je Google Maps-tijdlijn een film. Je ziet je reizen als gekleurde lijnen over de kaart groeien, een teller telt je kilometers en balken laten zien hoeveel je fietst en loopt. Jij kiest de periode: een heel jaar, een maand, een weekend of die ene vakantie.

![Zes beelden uit een voorbeeldfilm van een reis door Portugal](voorbeeld/voorbeeld.jpg)

> **Let op: je deelt je eigen locatiegegevens met een AI-tool.** In je tijdlijn staat waar je woont, werkt en bent geweest, met datum en tijd. Om de film te maken voeg je dat bestand toe aan een chat met Claude. Kijk vooraf naar de privacy-instellingen van je account en kies of je dat wilt. Twijfel je? Probeer het eerst met de [verzonnen voorbeeldtijdlijn](voorbeeld/voorbeeld-tijdlijn.json).

Dit is een skill voor [Claude](https://claude.ai). Een skill is een pakketje met uitleg en gereedschap. Je hoeft niets te kunnen programmeren: jij praat gewoon Nederlands, Claude doet het technische werk.

## Dit heb je nodig

- Een account bij Claude. Een gratis account kan genoeg zijn, al kan de limiet daarvan krap zijn voor een film.
- Een Android-telefoon of iPhone waarop de **tijdlijn** van Google Maps aanstaat. Stond die uit, dan is er helaas niets om te laten zien.
- Een computer om de skill één keer te installeren.

## Zo doe je het

### Stap 1. Installeer de skill (één keer)

1. Download **mijn-jaar-op-de-kaart.zip** bij [Releases](../../releases). Pak het bestand niet uit.
2. Open [claude.ai](https://claude.ai) en ga naar **Settings > Capabilities**. Zet **Code execution and file creation** aan.
3. Klik links op **Plugins**, dan op **Add** en **Upload plugin**, en kies het zipbestand. Zie je links **Customize**? Ga dan naar **Customize > Skills**, klik op de plus en kies **Upload a skill**.

Namen van knoppen veranderen soms. Kom je er niet uit, kijk dan op [de hulppagina van Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude).

### Stap 2. Haal je tijdlijn van je telefoon

**Android:** Instellingen > Locatie > Locatieservices > Tijdlijn > Tijdlijngegevens exporteren.

**iPhone:** Google Maps > je profielfoto > Instellingen > Persoonlijke content > Tijdlijngegevens exporteren.

Bewaar het bestand op een plek die je terugvindt.

### Stap 3. Vraag om je film

Begin een nieuwe chat, voeg het bestand toe en schrijf bijvoorbeeld:

> Maak van mijn tijdlijn een film van mijn vakantie in Portugal, van 12 tot en met 23 juli 2025.

of

> Maak mijn jaar op de kaart van 2026.

Noem je geen periode, dan vraagt Claude ernaar. Je krijgt eerst een paar vragen en stilstaande beelden. Klopt alles, dan maakt Claude de film. Dat duurt een paar minuten.

### Eerst proberen zonder je eigen gegevens?

Gebruik [voorbeeld-tijdlijn.json](voorbeeld/voorbeeld-tijdlijn.json). Die is helemaal verzonnen. Vraag om de periode 12 tot en met 23 juli 2025. Zo ziet [het resultaat](voorbeeld/voorbeeldfilm.mp4) eruit.

## Je privacy

- **Je tijdlijn is heel persoonlijk.** Er staat in waar je woont, werkt en komt. Je deelt het bestand met Claude om de film te maken. Wil je dat niet, gebruik de skill dan niet. Zet het bestand nooit op GitHub of ergens anders online.
- **De film verbergt je adressen.** Lijnen binnen 500 meter van je huis, je werk en plekken waar je vaak komt, worden weggeknipt. Je woonplaats blijft wel herkenbaar.
- **Alleen je eigen tijdlijn.** Gebruik geen bestand van iemand anders zonder toestemming.
- De skill haalt niets op van internet en stuurt zelf niets door. De code staat hier open, dus je kunt het nakijken.

## Wat er mis kan gaan

- **Google vergist zich.** Zeilen heet soms lopen of skiën. Claude legt opvallende ritten aan je voor.
- **Er ontbreken stukken.** Stond je telefoon uit, dan zie je daar een rechte lijn.
- **Meerijden telt als auto.** Google ziet het verschil niet.
- **In één stad blijft de kaart leeg.** Er staan grote wegen, rivieren en plaatsen op, geen straten.

## Meer weten

De code is vrij te gebruiken (MIT). De kaarten komen van Natural Earth en NASA. Alle licenties staan in [LICENSE.md](LICENSE.md). Dit project hoort niet bij Google of Anthropic.

---

# My year on the map

Turn your Google Maps Timeline into a film. Your trips grow over the map as coloured lines, a counter adds up the kilometres and bars show how much you cycle and walk. You choose the period: a year, a month, a weekend or that one holiday.

> **Please note: you share your own location data with an AI tool.** Your Timeline shows where you live, work and have been, with dates and times. To make the film you add that file to a chat with Claude. Check your account's privacy settings first and decide whether you want that. Not sure? Try the [invented example timeline](voorbeeld/voorbeeld-tijdlijn.json).

This is a skill for [Claude](https://claude.ai). You need no coding: you chat, Claude does the technical work.

1. **Install (once, on a computer).** Download **mijn-jaar-op-de-kaart.zip** from [Releases](../../releases) and leave it zipped. In Claude, turn on **Settings > Capabilities > Code execution and file creation**. Then choose **Plugins > Add > Upload plugin**, or **Customize > Skills > + > Upload a skill**, and pick the zip. [Claude's help page](https://support.claude.com/en/articles/12512180-use-skills-in-claude) has the current steps.
2. **Export your Timeline.** Android: Settings > Location > Location services > Timeline > Export Timeline data. iPhone: Google Maps > profile picture > Settings > Personal content > Export Timeline data.
3. **Ask.** Start a new chat, add the file and write: *"Make a film of my holiday in Portugal from my timeline, 12 to 23 July 2025."* Claude asks a few questions, shows stills first and then makes the film.

Want to try it first? Use the invented [example timeline](voorbeeld/voorbeeld-tijdlijn.json) with 12 to 23 July 2025. The words in the film can be in Dutch, English, German, French or Spanish.

**Privacy.** A timeline shows where you live and work. You share the file with Claude to make the film; never put it online. Lines within 500 metres of home, work and places you visit often are cut away, though your home town stays recognisable. Only use your own timeline. The skill itself downloads and sends nothing.

**Good to know.** Google makes mistakes, missing pieces become straight lines, being driven counts as car, and a film within one city looks empty because the map has no streets.

Code: MIT. Maps: Natural Earth and NASA. See [LICENSE.md](LICENSE.md). Not affiliated with Google or Anthropic.
