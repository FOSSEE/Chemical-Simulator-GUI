within Simulator.Files.ThermodynamicPackages;

partial model BaseThermo
  parameter Integer Nc;
  parameter Simulator.Files.ChemsepDatabase.GeneralProperties C[Nc];
  Real P(unit = "Pa", min = 0, start = 101325);
  Real T(unit = "K", min = 0, start = max(sum(C[:].Tb) / Nc, 300));
  Real K_c[Nc](each min = 0), Cpres_p[3], Hres_p[3], Sres_p[3];
  Real gma_c[Nc], gmabubl_c[Nc], gmadew_c[Nc];
  Real philiqbubl_c[Nc], phivapdew_c[Nc], Pvap_c[Nc];
end BaseThermo;
