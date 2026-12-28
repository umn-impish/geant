#include <chrono>
#include <ctime>
#include <filesystem>
#include <sstream>
#include <string>

#include "G4AccumulableManager.hh"
#include "G4AutoLock.hh"
#include "G4Event.hh"
#include "G4Run.hh"
#include "G4SystemOfUnits.hh"
#include "G4THitsCollection.hh"
#include "G4VHitsCollection.hh"

#include <analysis.hh>
#include <configs.hh>
#include <hits.hh>

namespace {
G4Mutex dataMux = G4MUTEX_INITIALIZER;

static std::string genBaseSubfolder(std::uint64_t milliz) {
  static const std::size_t TIME_FMT_LEN = 256;
  static std::array<char, TIME_FMT_LEN> tmFmtAry;

  std::time_t secondz = milliz / 1e3;
  std::strftime(tmFmtAry.data(), TIME_FMT_LEN, "%F-%T",
                std::localtime(&secondz));
  const char *d = tmFmtAry.data();
  return std::string(d);
}
} // namespace

uint32_t Analysis::runNumber = 0;

Analysis::Analysis()
    : crystOut("cryst-out", false), passthruOut("passthru-out", false),
      specIn("spec-in", false), siOut("sipm-out", false),
      scintOut("scint-phots-out", false),
      cfgOut("simulation-configuration", false) {
  wrappers = {&crystOut, &passthruOut, &specIn, &siOut, &scintOut, &cfgOut};
}

Analysis &Analysis::instance() {
  static Analysis an;
  return an;
}

Analysis::~Analysis() {}

std::uint32_t Analysis::currentRunNumber() { return runNumber; }

void Analysis::initFiles(G4bool isMaster) {
  G4AutoLock l(&dataMux);
  if (!isMaster)
    return;

  G4AccumulableManager::Instance()->Reset();

  using clk = std::chrono::system_clock;
  auto nowOut = std::chrono::duration_cast<std::chrono::milliseconds>(
      clk::now().time_since_epoch());
  auto cnt = nowOut.count();

  (void)++runNumber;
  for (auto *w : wrappers) {
    w->reset(cnt);
  }
}

void Analysis::saveFiles(G4bool isMaster) {
  G4AutoLock l(&dataMux);
  if (!isMaster)
    return;

  saveConfig();

  for (auto &w : wrappers) {
    w->file().flush();
    w->file().close();
  }
}

void Analysis::saveConfig() {
  // writing doesn't work; try copying the file.
  const std::string cfgFn = GlobalConfigs::instance().fileName();
  const std::string destFn = cfgOut.buildFilename();
  cfgOut.file().flush();
  cfgOut.file().close();

  std::filesystem::remove(destFn);
  std::filesystem::copy(cfgFn, destFn);
}

void Analysis::saveEvent(const G4Event *evt) {
  G4AutoLock l(&dataMux);
  saveIncidentSpectrumChunk();
  static const std::vector<VirtualHit *> empty;

  auto *hcote = evt->GetHCofThisEvent();
  if (hcote == nullptr)
    return;

  G4int numHitColl = hcote->GetNumberOfCollections();
  for (G4int i = 0; i < numHitColl; ++i) {
    const auto *hc = hcote->GetHC(i);
    if (hc == nullptr)
      continue;
    processHitCollection(hc);
  }
}

void Analysis::processHitCollection(const G4VHitsCollection *hc) {
  if (hc == nullptr)
    return;

  const auto *concreteHc =
      static_cast<const G4THitsCollection<VirtualHit> *>(hc);
  const auto *vec = concreteHc->GetVector();
  if (vec == nullptr || vec->size() == 0)
    return;

  const auto *testHit = (*vec)[0];
  if (testHit->hitType() == VirtualHit::HitType::Si) {
    saveSiHits(vec);
  } else if (testHit->hitType() == VirtualHit::HitType::Crystal) {
    saveCrystalHits(vec);
  } else if (testHit->hitType() == VirtualHit::HitType::Passthru) {
    savePassthruHits(vec);
  } else {
    G4Exception("src/Analysis.cc processHitCollection", "", FatalException,
                "unrecognized hit. what?");
  }
}

void Analysis::addPrimaryInfo(PrimaryInfo &&inf) {
  G4AutoLock l(&dataMux);
  primariesChunk.push_back(inf);
}

/// Save a chunk of the incident spectrum.
/// Output format, per line: (track ID, energy, projected area of detector (-1
/// if unused))
void Analysis::saveIncidentSpectrumChunk() {
  for (auto const &[energy, area, evt_id] : primariesChunk) {
    specIn.file() << evt_id << ' ';
    specIn.file() << energy / keV;
    specIn.file() << ' ' << area / cm2;
    specIn.file() << std::endl;
  }
  primariesChunk.clear();
}

void Analysis::printSiHits(const std::vector<VirtualHit *> *vec) {
  G4cout << "there were " << vec->size() << " silicon hits" << G4endl;
  G4cout.flush();
}

/// Save the crystal hits out into a text file.
/// Format: (track ID, event ID, x, y, z, E for hit)
/// Changed ~Dec 2026: we have no options to sum across total energy dep,
/// momentum per hit, etc., just to keep the code simple.
/// Can add that back if we want.
void Analysis::saveCrystalHits(const std::vector<VirtualHit *> *vec) {
  for (const auto &h : *vec) {
    auto hit = static_cast<CrystalHit *>(h);
    auto r = hit->position;
    crystOut.file() << '(' << hit->eventId << ',' << hit->trackId << ','
                    << r.x() / mm << ',' << r.y() / mm << ',' << r.z() / mm
                    << ',' << hit->depositedEnergy / keV << ") ";
  }
  crystOut.file() << std::endl;
}

/// Save the gamma hits from a passthru detector to the appropriate file.
/// The output format is (event ID, track ID, x, y, z, px, py, pz, track_len)
/// where |p| = E/c,
/// and track_len is the length (mm) of the track inside the passthru detector.
void Analysis::savePassthruHits(const std::vector<VirtualHit *> *hits_vec) {
  // Write out the track identifiers,
  // and save position + momentum information
  for (const auto &hit : *hits_vec) {
    auto pthit = static_cast<const PassthruHit *>(hit);
    const auto r = pthit->position;
    // Momentum here is already the full particle momentum;
    // assuming a photon, it is the total energy multiplied by the direction.
    const auto p = pthit->momentum;
    passthruOut.file() << '(' << pthit->eventId << ',' << pthit->trackId << ','
                       << r.x() / mm << ',' << r.y() / mm << ',' << r.z() / mm
                       << ',' << p.x() / keV << ',' << p.y() / keV << ','
                       << p.z() / keV << ',' << pthit->track_length / mm
                       << ") ";
  }
  passthruOut.file() << std::endl;
}

/// Save the (x, y, z, time of arrival) for each hit on a SiPM
/// from an optical photon.
void Analysis::saveSiHits(const std::vector<VirtualHit *> *vec) {
  for (const auto *h : *vec) {
    const auto *hit = static_cast<const SiHit *>(h);
    const auto &r = hit->position;
    const auto tofa = hit->arrivalTime;
    siOut.file() << "(" << r.x() / mm << ',' << r.y() / mm << ',' << r.z() / mm
                 << ',' << tofa / ns << ") ";
  }
  siOut.file() << std::endl;
}

void Analysis::saveScintillated(std::size_t num) {
  G4AutoLock l(&dataMux);
  if (num == 0)
    return;
  // # scintillated per event can vary
  scintOut.file() << num << std::endl;
}

// filewrapper below

AnalysisFileWrapper::AnalysisFileWrapper(const G4String &fnPfx, bool isBinary)
    : isBinary(isBinary), fileNamePrefix(fnPfx) {}

AnalysisFileWrapper::~AnalysisFileWrapper() {}

void AnalysisFileWrapper::reset(std::uint64_t newTimePfx) {
  outf.flush();
  outf.close();
  if (newTimePfx)
    timePfx = newTimePfx;
  auto fn = buildFilename();
  auto openMode = isBinary ? std::ios::out : (std::ios::out | std::ios::binary);
  outf.open(fn, openMode);
}

G4String AnalysisFileWrapper::buildFilename() {
  auto fold = genBaseSubfolder(timePfx);
  auto pfx = GlobalConfigs::instance().configOption<std::string>("save-prefix");
  std::stringstream ss;
  ss << pfx << "-run" << Analysis::currentRunNumber() << "-" << fold;
  auto prefixedFolder = ss.str();

  std::filesystem::path outPath(
      GlobalConfigs::instance().configOption<std::string>("data-dir"));
  auto p = outPath / prefixedFolder;
  if (!std::filesystem::exists(p))
    std::filesystem::create_directory(p);

  ss.str("");
  ss << p.string() << "/" << fileNamePrefix << (isBinary ? ".bin" : ".tab");

  return ss.str();
}
