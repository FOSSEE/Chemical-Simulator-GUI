
class EngStm():

    def __init__(self, name='Engstm'):
        self.name = name
        self.type = 'EngStm'
        self.OM_data_init = ''
        self.OM_data_eqn = ''

    def OM_Flowsheet_Init(self, addedcomp=None):
        self.OM_data_init = (
            'Simulator.Streams.EnergyStream ' + self.name + ';\n'
        )
        return self.OM_data_init

    def OM_Flowsheet_Eqn(self, addedcomp=None):
        self.OM_data_eqn = ''
        return self.OM_data_eqn                                         

    # Compatibility with Flowsheet.py method names
    def OM_Flowsheet_Initialize(self):
        return self.OM_Flowsheet_Init()

    def OM_Flowsheet_Equation(self, addedcomp=None, mode=None):
        return self.OM_Flowsheet_Eqn(addedcomp)
                            