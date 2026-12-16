import { useT } from '../i18n'
import { Section, How } from '../components/common'
import PageHeader from '../components/PageHeader'

const GITHUB = (import.meta.env.VITE_GITHUB_URL as string | undefined) ?? 'https://github.com/Xialai-Kulimi/treegraph'

export default function About() {
  const tr = useT()
  const DATA: { name: string; licence: string; use: string; href?: string }[] = [
    { name: tr('about.taipeiCityStreetTreeInventory'), licence: tr('about.openGovernmentDataLicence10'), use: tr('about.downloadedAndRedistributedInTheRepository'), href: 'https://data.taipei/' },
    { name: tr('about.newTaipeiCityStreetTreeInventory'), licence: tr('about.openGovernmentDataLicence10'), use: tr('about.downloadedAndRedistributedInTheRepository'), href: 'https://data.ntpc.gov.tw/' },
    { name: tr('about.taicolCatalogueOfLifeInTaiwan'), licence: tr('about.ccBY40'), use: tr('about.taxonIDsAcceptedNamesSynonymsClassification'), href: 'https://taicol.tw/' },
    { name: tr('about.wikidata'), licence: tr('about.cc0'), use: tr('about.qidsAndUsesP366'), href: 'https://www.wikidata.org/' },
    { name: tr('about.chineseWikipedia'), licence: tr('about.ccBYSA40'), use: tr('about.articleTextForLLMExtractionShown'), href: 'https://zh.wikipedia.org/' },
    { name: tr('about.inaturalist'), licence: tr('about.perObservationLicences'), use: tr('about.floweringMonthHistogramsPhotosAreLinked'), href: 'https://www.inaturalist.org/' },
    { name: tr('about.forestryAgencyNativeTreePlatform'), licence: tr('about.linkedNotRedistributed'), use: tr('about.shortExcerptsWithALinkTo'), href: 'https://www.forest.gov.tw/' },
    { name: tr('about.ntustCampusPlantGuide'), licence: tr('about.linkedNotRedistributed'), use: tr('about.shortExcerptsWithALinkFetch'), href: 'https://www.ntust.edu.tw/' },
  ]
  const RELATED: [string, string, string][] = [
    [tr('about.municipalTreeInventoriesTaipeiNewTaipei'), tr('about.tablesOfIndividualTrees'), tr('about.noSpeciesSemanticsInconsistentNamesNo')],
    [tr('about.taicol'), tr('about.authoritativeNamesAndClassification'), tr('about.noLocationsTraitsOrPhenology')],
    [tr('about.forestryNativeTreePlatform'), tr('about.curatedDescriptionsOfNativeTrees'), tr('about.nativeSpeciesOnlyFreeTextNo')],
    [tr('about.plantOntologiesPlantOntologyDarwinCore'), tr('about.vocabulariesForTraitsAndOccurrences'), tr('about.noTaiwanDataWeReuseTheir')],
    [tr('about.graphragMicrosoft2024'), tr('about.graphStructuredRetrievalForLLMs'), tr('about.buildsGraphsWithoutAnOntologyOurs')],
  ]
  return (
    <>
      <PageHeader page="about" lede={tr('about.lede')} intro={tr('about.intro')} />
      <div className="grid two" style={{ alignItems: 'start' }}>
        <Section title={tr('about.team')}>
          <div className="card">
            <ul style={{ margin: 0, paddingLeft: 18 }}>
              <li>曹禕中</li>
              <li>陳怡蓁</li>
              <li>廖子儀</li>
              <li>王怡璇</li>
            </ul>
          </div>
        </Section>
        <Section title={tr('about.code')}>
          <div className="card">
            {GITHUB ? <a className="btn primary" href={GITHUB} target="_blank" rel="noreferrer">{tr('about.sourceOnGitHub')}</a> : <span className="pill amber">{tr('about.githubLinkPublishedWithTheFinal')}</span>}
            <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>{tr('about.theRepositoryRebuildsEveryArtifactOn')}</p>
          </div>
        </Section>
      </div>

      <Section title={tr('about.dataSourcesAndLicences')}>
        <div className="table-wrap">
          <table className="t">
            <thead><tr><th>{tr('about.source')}</th><th>{tr('about.licence')}</th><th>{tr('about.howWeUseIt')}</th></tr></thead>
            <tbody>{DATA.map((d) => <tr key={d.name}><td>{d.href ? <a href={d.href} target="_blank" rel="noreferrer">{d.name}</a> : d.name}</td><td>{d.licence}</td><td className="small">{d.use}</td></tr>)}</tbody>
          </table>
        </div>
      </Section>

      <Section title={tr('about.relatedWork')}>
        <div className="table-wrap">
          <table className="t">
            <thead><tr><th>{tr('about.system')}</th><th>{tr('about.whatItOffers')}</th><th>{tr('about.whatItLacksWhichWeAdd')}</th></tr></thead>
            <tbody>{RELATED.map(([a, b, c]) => <tr key={a}><td><strong>{a}</strong></td><td>{b}</td><td>{c}</td></tr>)}</tbody>
          </table>
        </div>
      </Section>

      <Section title={tr('about.limitationsAndFutureWork')}>
        <ul>
          <li>{tr('about.coverageIsTaipeiAndNewTaipei')}</li>
          <li>{tr('about.traitsExtractedByTheLLMDepend')}</li>
          <li>{tr('about.theFiveQuestionComparisonIsSmall')}</li>
          <li>{tr('about.panoramaScenesS03S05AwaitOn')}</li>
        </ul>
      </Section>
      <How>
        <p>{tr('about.pythonBuildsTheGraphRdflibOwlrl')}</p>
      </How>
    </>
  )
}
