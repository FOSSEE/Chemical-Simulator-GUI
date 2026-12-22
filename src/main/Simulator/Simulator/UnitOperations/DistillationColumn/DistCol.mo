
within Simulator.UnitOperations.DistillationColumn;

model DistCol
  extends Simulator.Files.Icons.DistillationColumn;

  parameter Integer Nc "Number of components";
  parameter Simulator.Files.ChemsepDatabase.GeneralProperties C[Nc];

  import data = Simulator.Files.ChemsepDatabase;

  parameter Boolean Bin_t[Nt] =
    Simulator.Files.OtherFunctions.colBoolCalc(Nt, Ni, InT_s);

  parameter Integer Nt = 4 "Number of stages";
  parameter Integer Nout = 0 "Number of side draws";
  parameter Integer NQ = 0 "Number of heat load";
  parameter Integer Ni = 1 "Number of feed streams";
  parameter Integer InT_s[Ni] "Feed stage location";
  parameter String Ctype = "Total";

  replaceable model CondenserModel =
    Simulator.UnitOperations.DistillationColumn.Cond;

  replaceable model ReboilerModel =
    Simulator.UnitOperations.DistillationColumn.Reb;

  replaceable model TrayModel =
    Simulator.UnitOperations.DistillationColumn.DistTray;

  CondenserModel condenser(
    Nc=Nc, C=C, Ctype=Ctype, Bin=Bin_t[1]);

  ReboilerModel reboiler(
    Nc=Nc, C=C, Bin=Bin_t[Nt]);

  TrayModel tray[Nt-2](
    each Nc=Nc, each C=C, Bin=Bin_t[2:Nt-1]);

  Real RR(min=0);

  Simulator.Files.Interfaces.matConn In_s[Ni](each Nc=Nc);
  Simulator.Files.Interfaces.matConn Dist(Nc=Nc);
  Simulator.Files.Interfaces.matConn Bot(Nc=Nc);
  Simulator.Files.Interfaces.enConn Cduty;
  Simulator.Files.Interfaces.enConn Rduty;
  Simulator.Files.Interfaces.matConn Out_s[Nout](each Nc=Nc);
  Simulator.Files.Interfaces.enConn En[NQ];

equation

  for i in 1:Ni loop
    if InT_s[i] == 1 then
      connect(In_s[i], condenser.In);
    elseif InT_s[i] == Nt then
      connect(In_s[i], reboiler.In);
    elseif InT_s[i] > 1 and InT_s[i] < Nt then
      In_s[i].P = tray[InT_s[i]-1].Pdmy1;
      In_s[i].T = tray[InT_s[i]-1].Tdmy1;
      In_s[i].F = tray[InT_s[i]-1].Fdmy1;
      In_s[i].x_pc = tray[InT_s[i]-1].xdmy1_pc;
      In_s[i].H = tray[InT_s[i]-1].Hdmy1;
      In_s[i].S = tray[InT_s[i]-1].Sdmy1;
      In_s[i].xvap = tray[InT_s[i]-1].xvapdmy1;
    end if;
  end for;

  connect(condenser.Out, Dist);
  connect(reboiler.Out, Bot);
  connect(condenser.En, Cduty);
  connect(reboiler.En, Rduty);

  for i in 1:Nt-3 loop
    connect(tray[i].Out_Liq, tray[i+1].In_Liq);
    connect(tray[i].In_Vap, tray[i+1].Out_Vap);
  end for;

  connect(tray[1].Out_Vap, condenser.In_Vap);
  connect(condenser.Out_Liq, tray[1].In_Liq);
  connect(tray[Nt-2].Out_Liq, reboiler.In_Liq);
  connect(reboiler.Out_Vap, tray[Nt-2].In_Vap);

  for i in 1:Nt-2 loop
    tray[i].P =
      condenser.P + i*(reboiler.P-condenser.P)/(Nt-1);
  end for;

  for i in 2:Nt-1 loop
    tray[i-1].OutType = "Null";
    tray[i-1].Out.x_pc = zeros(3,Nc);
    tray[i-1].Out.F = 0;
    tray[i-1].Out.H = 0;
    tray[i-1].Out.S = 0;
    tray[i-1].Out.xvap = 0;
    tray[i-1].Q = 0;
  end for;

  RR = condenser.Fliqout / condenser.Out.F;

  annotation(
    Icon(coordinateSystem(extent={{-250,-600},{250,600}})),
    Diagram(coordinateSystem(extent={{-250,-600},{250,600}})),
    __OpenModelica_commandLineOptions="");

end DistCol;
