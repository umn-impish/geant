#pragma once

#include <G4ThreeVector.hh>
#include <G4VHit.hh>

struct VirtualHit : public G4VHit {
  const G4ThreeVector position;

  VirtualHit(const G4ThreeVector &position);
  ~VirtualHit() = 0;

  enum class HitType { Si, Crystal, Passthru };
  virtual HitType hitType() const = 0;

  virtual void Draw() override;
};

struct SiHit : public VirtualHit {
  const G4double arrivalTime;
  const G4double depositedEnergy;
  // TODO: add track ID + event ID

  SiHit(const G4ThreeVector &position, G4double arrivalTime,
        G4double depositedEnergy);
  ~SiHit() = default;
  const SiHit &operator=(const SiHit &rhs);
  bool operator==(const SiHit &rhs);

  HitType hitType() const override;

  void *operator new(size_t);
  void operator delete(void *);
};

struct CrystalHit : public VirtualHit {
  const G4double depositedEnergy;
  const G4int trackId;
  const G4int eventId;

  CrystalHit(G4double depositedEnergy, const G4ThreeVector &position,
             G4int trackId_, G4int eventId_);
  ~CrystalHit() = default;
  const CrystalHit &operator=(const CrystalHit &rhs);

  HitType hitType() const override;

  void *operator new(size_t);
  void operator delete(void *);
};

/// A hit from a passthru detector:
/// position, momentum, and track length,
/// along with their associated track + event IDs
struct PassthruHit : public VirtualHit {
  const G4ThreeVector momentum;
  const G4double track_length;
  const G4int trackId;
  const G4int eventId;

  PassthruHit(const G4ThreeVector &r, const G4ThreeVector &p, G4double tracklen,
              G4int trackid, G4int evtid);
  ~PassthruHit() = default;

  HitType hitType() const override;

  void *operator new(size_t);
  void operator delete(void *);
};

using PerfectHit = PassthruHit;
