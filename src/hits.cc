#include <hits.hh>

#include <G4Allocator.hh>
#include <G4Circle.hh>
#include <G4Point3D.hh>
#include <G4UnitsTable.hh>
#include <G4VVisManager.hh>
#include <G4VisAttributes.hh>

G4ThreadLocal G4Allocator<SiHit> *sialloc = nullptr;
G4ThreadLocal G4Allocator<CrystalHit> *cralloc = nullptr;
G4ThreadLocal G4Allocator<PassthruHit> *ptalloc = nullptr;

VirtualHit::VirtualHit(const G4ThreeVector &position) : position{position} {}

VirtualHit::~VirtualHit() {}

void VirtualHit::Draw() {
  auto *visMan = G4VVisManager::GetConcreteInstance();
  if (visMan == nullptr)
    return;

  G4Circle c(position);
  c.SetDiameter(G4VMarker::screen, 5);

  c.SetFillStyle(G4Circle::filled);
  G4VisAttributes a(G4Color(1, 0, 0));
  c.SetVisAttributes(a);
  visMan->Draw(c);
}

SiHit::SiHit(const G4ThreeVector &position, G4double arrivalTime,
             G4double depositedEnergy)
    : VirtualHit{position}, arrivalTime{arrivalTime},
      depositedEnergy{depositedEnergy} {}

VirtualHit::HitType SiHit::hitType() const { return HitType::Si; }

void *SiHit::operator new(size_t) {
  if (sialloc == nullptr)
    sialloc = new G4Allocator<SiHit>;
  return (void *)sialloc->MallocSingle();
}

void SiHit::operator delete(void *h) { sialloc->FreeSingle((SiHit *)h); }

CrystalHit::CrystalHit(G4double depositedEnergy, const G4ThreeVector &position,
                       G4int trackId_, G4int eventId_)
    : VirtualHit{position}, depositedEnergy{depositedEnergy}, trackId{trackId_},
      eventId{eventId_} {}

VirtualHit::HitType CrystalHit::hitType() const { return HitType::Crystal; }

void *CrystalHit::operator new(size_t) {
  if (cralloc == nullptr)
    cralloc = new G4Allocator<CrystalHit>;
  return (void *)cralloc->MallocSingle();
}

void CrystalHit::operator delete(void *h) {
  cralloc->FreeSingle((CrystalHit *)h);
}

PassthruHit::PassthruHit(const G4ThreeVector &position,
                         const G4ThreeVector &momentum, G4double tracklen,
                         G4int trackId, G4int eventId)
    : VirtualHit{position}, momentum{momentum}, track_length{tracklen},
      trackId{trackId}, eventId{eventId} {}

VirtualHit::HitType PassthruHit::hitType() const { return HitType::Passthru; }

void *PassthruHit::operator new(size_t) {
  if (ptalloc == nullptr)
    ptalloc = new G4Allocator<PassthruHit>;
  return (void *)ptalloc->MallocSingle();
}

void PassthruHit::operator delete(void *h) {
  ptalloc->FreeSingle((PassthruHit *)h);
}
