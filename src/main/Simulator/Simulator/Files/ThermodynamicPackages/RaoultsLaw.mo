within Simulator.Files.ThermodynamicPackages;

model RaoultsLaw
  extends BaseThermo;

equation
  for i in 1:Nc loop
    gma_c[i] = 1;
    gmabubl_c[i] = 1;
    gmadew_c[i] = 1;
    philiqbubl_c[i] = 1;
    phivapdew_c[i] = 1;
  end for;

  for i in 1:Nc loop
    Pvap_c[i] =
      Simulator.Files.ThermodynamicFunctions.Psat(C[i].VP, T);
  end for;

  for j in 1:Nc loop
    K_c[j] = Pvap_c[j] / P;
  end for;

  Cpres_p[:] = zeros(3);
  Hres_p[:] = zeros(3);
  Sres_p[:] = zeros(3);
end RaoultsLaw;