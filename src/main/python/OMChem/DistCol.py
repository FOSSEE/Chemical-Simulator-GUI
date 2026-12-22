from OMChem.EngStm import EngStm
class DistCol():
    counter = 1
    def __init__(self,name='DistCol', numStage = None,numFeeds = None,feedStages = None):
        self.numStage = numStage
        self.numFeeds=numFeeds
        self.feedStages=feedStages
        self.name = name + str(DistCol.counter) 
        self.OM_data_eqn = ''
        self.OM_data_init = ''
        self.InputStms = None
        self.OutputStms = None
        self.EngStm1 = EngStm(name='EngStm1'+self.name)
        self.EngStm2 = EngStm(name='EngStm2'+self.name)
        self.count = DistCol.counter
        self.thermoPackage = 'RaoultsLaw'
        self.type = 'DistCol'
        self.mode = None
        self.condType=''
        self.modeVal = None
        self.condP=None
        self.rebP=None

        # new 
        self.no_of_input = 2 
        self.no_of_output = 2  
        DistCol.counter += 1  

    def getname(self):
        return self.name

    def connect(self,InputStms = None,OutputStms = None):
        self.InputStms = InputStms
        self.OutputStms = OutputStms

    def modesList(self):
        return ["refluxRatio","sideDrawMolFlo","T"]

    def paramgetter(self,mode="refluxRatio"):
        self.mode=mode
        dict = { "numStage" : None,"numFeeds" :None,"feedStages" :None,"thermoPackage":None,"condType":None,self.mode:None,"condenser.P":None,"reboiler.P":None}
        return dict
        
    def paramsetter(self,dict):
        self.numStage = dict["numStage"]
        self.numFeeds = dict["numFeeds"]
        self.feedStages = dict["feedStages"].split(",")
        self.modeVal=dict[self.mode]
        self.condP=dict["condenser.P"]
        self.rebP=dict["reboiler.P"]
        self.condType=dict["condType"]
  
    def OM_Flowsheet_Init(self, addedcomp):
        self.OM_data_init = ''
        self.OM_data_init = self.OM_data_init + 'model Condenser\n'
        self.OM_data_init += 'extends Simulator.UnitOperations.DistillationColumn.Cond;\n'
        self.OM_data_init += 'extends Simulator.Files.ThermodynamicPackages.'+self.thermoPackage+';\n'
        self.OM_data_init = self.OM_data_init + 'end Condenser;\n'

        self.OM_data_init = self.OM_data_init + 'model Tray\n'
        self.OM_data_init += 'extends Simulator.UnitOperations.DistillationColumn.DistTray;\n'
        self.OM_data_init += 'extends Simulator.Files.ThermodynamicPackages.'+self.thermoPackage+';\n'
        self.OM_data_init = self.OM_data_init + 'end Tray;\n'

        self.OM_data_init = self.OM_data_init + 'model Reboiler\n'
        self.OM_data_init += 'extends Simulator.UnitOperations.DistillationColumn.Reb;\n'
        self.OM_data_init += 'extends Simulator.Files.ThermodynamicPackages.'+self.thermoPackage+';\n'
        self.OM_data_init = self.OM_data_init + 'end Reboiler;\n'

        self.OM_data_init += "model distCol" + str(self.count) + "\n"

        self.OM_data_init += (
            "extends Simulator.UnitOperations.DistillationColumn.DistCol(\n"
            "  redeclare model CondenserModel = Condenser,\n"
            "  redeclare model ReboilerModel = Reboiler,\n"
            "  redeclare model TrayModel = Tray);\n"
        )

        self.OM_data_init += "end distCol" + str(self.count) + ";\n"

        comp_count = len(addedcomp)
        self.OM_data_init = self.OM_data_init + (
        "distCol"+str(self.count)+" "+ self.name + "(Nc = " + str(comp_count))
        self.OM_data_init = self.OM_data_init + (",comp = {")
        comp = str(addedcomp).strip('[').strip(']')
        comp = comp.replace("'", "")
        self.feedStages=str(self.feedStages).strip('[').strip(']')
        self.feedStages = self.feedStages.replace("'", "")
        self.OM_data_init = self.OM_data_init + comp + ("},")+("noOfStages="+self.numStage+","+"noOfFeeds="+self.numFeeds+",feedStages="+"{"+self.feedStages+"}"+",condenser.condType="+"\""+self.condType+"\""+");\n")
        self.OM_data_init = self.OM_data_init + 'Simulator.Streams.EnergyStream '+self.EngStm1.name+';\n'
        self.OM_data_init = self.OM_data_init + 'Simulator.Streams.EnergyStream '+self.EngStm2.name+';\n'
        return self.OM_data_init

    def OM_Flowsheet_Eqn(self, addedcomp):
        self.OM_data_eqn = ''
        self.OM_data_eqn = self.OM_data_eqn + ('connect('+self.name+'.'+'condenser_duty'+','+ self.EngStm1.name+'.In);\n')
        self.OM_data_eqn = self.OM_data_eqn + ('connect('+self.name+'.En2'+', '+self.EngStm2.name+'.In);\n')
        self.OM_data_eqn = self.OM_data_eqn + ('connect('+self.name+'.Out1'+", "+self.OutputStms[0].name+'.In);\n')
        self.OM_data_eqn = self.OM_data_eqn + ('connect('+self.name+'.Out2'+", "+self.OutputStms[1].name+'.In);\n')
        for i in range(len(self.InputStms)):
            self.OM_data_eqn = self.OM_data_eqn + ('connect('+self.InputStms[i].name+'.Out'+", "+self.name+'.In['+str(i+1)+']);\n')
        self.OM_data_eqn = self.OM_data_eqn + (self.OutputStms[1].name+'.'+'totMolFlow[1] = '+str(self.OutputStms[1].Prop['totMolFlo[1]'])+';\n')
        if self.mode=="refluxRatio":
            self.OM_data_eqn = self.OM_data_eqn + (self.name+'.'+str(self.mode)+'='+ str(self.modeVal) + ';\n')
        else:
            self.OM_data_eqn = self.OM_data_eqn + (self.name+'.condenser.'+self.mode+'='+ str(self.modeVal) + ';\n')
        
        self.OM_data_eqn = self.OM_data_eqn + self.name +'.reboiler.P='+self.rebP+';\n'
        self.OM_data_eqn = self.OM_data_eqn + self.name +'.condenser.P='+self.condP+';\n'
        return self.OM_data_eqn
        
