import csv
import pdb
import yaml
import json
import sys
import os
import argparse
import copy


# Globals
networkList = []
switchList  = []
routerList  = []
endptList   = []
intrfcList  = []
intrfcTypeList = []
intrfcTypeDict = {}
knownIntrfcs= {}

connectionsList = []
flowList = []

switchNames = {}
routerNames = {}
endptNames = {}
networkNames = {}
devNames = {}

devType = {}

validateFlag = False

devDesc = []

netIdx = {}
netKeys = ('name','netscale','media_type','switches','endpoints','routers','groups','param')
netReq = ('name','media_type')

switchIdx = {}
routerIdx = {}
devKeys = ('name','model','groups','param', 'dev_op')
routerReq = ('name','model')
switchReq = ('name','model')
devReq  = ('name','model')

endptIdx = {}
endptKeys = ('name','model','cores','groups','accel','param')
endptReq = ('name','model')

intrfcIdx = {}
intrfcKeys = ('type','ingress_func','egress_func','param')
intrfcReq = ('type')

flowIdx = {}
flowKeys = ('name','src_endpt','dst_endpt','mode','req_rate','framesize','groups','param')
flowReq = ('name','src_endpt', 'dst_endpt','mode','req_rate','framesize')

connIdx = {}
connKeys = ('device_1','intrfc_1','device_2','intrfc_2','directed','network','bidirectional')
connReq = ('device_1', 'intrfc_1','device_2','intrfc_2','directed','network','bidirectional')

networks = False
switches = False
routers  = False
endpoints = False
connections = False

modelDict = {}

devNetworks = {'switch':{}, 'router': {}, 'endpt':{} }


def findIdxes(row, keys, idxDict, required, skipFirst):
    firstCell = 1 if skipFirst else 0

    for idx in range(firstCell, len(row)):
        cell = row[idx].replace('#','')
        cell = cell.strip()
        cell = cell.replace(' ','_')
        if len(cell) == 0:
            continue
        if not cell in keys:
            print(f"cell label {row[idx]} not recognized")
            continue
        idxDict[cell] = idx

    # check that all columns required are present
    missing = False
    for req in required:
        if req not in required:
            print(f"required column {req} not found in label column")
            missing = True
    if missing:
        exit(1) 

def cleanCell(cell):
    pieces = cell.split(',')
    for idx in range(0, len(pieces)):
        p = pieces[idx].strip()
        p = p.replace(' ','_')
        pieces[idx] = p
    return ','.join(pieces)


def rtnCell(row, idx, req, key):
    firstCell = "".join(row[0].split())
    checkFirst = len(firstCell)>0
    if key in idx:
        value = cleanCell(row[idx[key]])
        if checkFirst and key in req and len(value) == 0:
            print(f"missing required value in cell {key}")
            exit(1)
        return value

    return ''

class Network:
    def __init__(self, row): 
        self.name = rtnCell(row, netIdx, netReq, 'name')
        self.netscale = rtnCell(row, netIdx, netReq, 'netscale')
        self.mediatype = rtnCell(row, netIdx, netReq, 'media_type')
        self.switches = []
        self.routers = []
        self.endpts  = []
        self.groups = []
        self.param = [] 

        networkNames[self.name] = self

    def addSwitch(self, switchName):
        if switchName not in self.switches:
            self.switches.append(switchName)

    def addEndpt(self, endptName):
        if endptName not in self.endpts:
            self.endpts.append(endptName)

    def addRouter(self, routerName):
        if routerName not in self.routers:
            self.routers.append(routerName)

    def addGroup(self, groupName):
        groupName = cleanCell(groupName)
        if groupName not in self.groups:
            self.groups.append(groupName)

    def addParam(self, param):
        param = cleanCell(param) 
        if param not in self.param:
            self.param.append(param)

    def validate(self):
        if not validateFlag:
            return True, ""

        msgs = []
        if len(self.netscale) and self.netscale not in ('LAN','WAN','T3','T2','T1'):
            msg = "network {} netscale '{}' not found in expected list".format(self.name, self.netscale)
            msgs.append(msg)

        if self.mediatype not in ('wired','wireless'):
            msg = "network {} media_type '{}' not found in expected list".format(self.name, self.mediatype)
            msgs.append(msg)

        for swtch in self.switches:
            if swtch not in switchNames:
                msg = 'network {} includes switch {} with no definition'.format(self.name, swtch)
                msgs.append(msg)

        for router in self.routers:
            if router not in routerNames:
                msg = 'network {} includes router {} with no definition'.format(self.name, router)
                msgs.append(msg)

        for endpt in self.endpts:
            if endpt not in endptNames:
                msg = 'network {} includes endpoint {} with no definition'.format(self.name, endpt)
                msgs.append(msg)

        if len(msgs) > 0:
            return False, '\n'.join(msgs)

        return True, ""

    def repDict(self):
        rd = {'name': self.name, 'groups': self.groups, 'netscale': self.netscale, 'mediatype': self.mediatype,
                  'endpts': self.endpts, 'switches': self.switches, 'routers': self.routers, 'param': self.param}
        return rd

    def attrbDict(self):
        rad = {'name': self.name, 'groups': self.groups, 'media': self.mediatype, 'scale': self.netscale}
        return rad

class Switch:
    def __init__(self, row): 
        global devType
        self.name = rtnCell(row, switchIdx, switchReq, 'name')
        self.model = rtnCell(row, switchIdx, switchReq, 'model')
        self.devType = 'Switch'
        self.groups = []
        self.faces = []
        self.intrfcs = []
        self.param = []
        self.dev_op = []

        self.netRef = {}

        devType[self.model] = 'Switch'
        
        switchNames[self.name] = self 
        devNames[self.name] = self

    def addGroup(self, groupName):
        groupName = cleanCell(groupName)
        if groupName not in self.groups:
            self.groups.append(groupName)

    def addNetwork(self, faces):
        faces = "".join(faces.split())
        if faces not in self.faces:
            self.faces.append(faces)

    def addIntrfc(self, intrfc):
        self.intrfcs.append(intrfc)

    def addDevOp(self, dev_op_code):
        dev_op_code = cleanCell(dev_op_code)
        if dev_op_code not in self.dev_op:
            self.dev_op.append(dev_op_code)

    def addParam(self, param):
        param = cleanCell(param) 
        if param not in self.param:
            self.param.append(param)

    def validate(self):
        if not validateFlag:
            return True, ""

        msgs = []
        if len(self.model) == 0:
            msg = 'switch {} lacks model description'.format(self.name)
            msgs.append(msg)

        if len(modelDict) > 0 and len(self.model) > 0 and self.model  not in modelDict['Switch']:
            msg = 'switch {} model {} not recognized from timing file'.format(self.name, self.model)
            msgs.append(msg)

        for code in self.faces:
            if code.find(',') > 0:
                netName, intrfcType = code.split(',')
            else:
                netName = code
                intrfcType = ''

            if net not in networkNames:
                msg = 'switch {} declares facing unknown network {}'.format(self.name, net)
                msgs.append(msg)

            if len(intrfcType) > 0 and intrfcType not in intrfcTypeDict:
                msg = f"switch {self.name} declares using unknown interface type {intrfcType}"
                msgs.append(msg)

        if len(msgs) > 0:
            return False, '\n'.join(msgs)

        return True, ""

    def repDict(self):
        rd = {'name': self.name, 'groups': self.groups, 'model': self.model, 'interfaces': self.intrfcs, \
            'param': self.param, 'dev_op': self.dev_op}
        return rd

    def attrbDict(self):
        rad = {'name': self.name, 'groups': self.groups, 'model': self.model}
        return rad

class Router:
    def __init__(self, row): 
        global devType
        self.name = rtnCell(row, routerIdx, routerReq, 'name')
        self.model = rtnCell(row, routerIdx, routerReq, 'model')
        self.devType = 'Router'
        self.groups = []
        self.faces = []
        self.intrfcs = []
        self.dev_op = []
        self.param = []
        
        self.netRef = {}
        
        routerNames[self.name] = self
        devNames[self.name] = self

        devType[self.model] = 'Router'

    def addGroup(self, groupName):
        groupName = cleanCell(groupName)
        if groupName not in self.groups:
            self.groups.append(groupName)

    def addIntrfc(self, intrfc):
        self.intrfcs.append(intrfc)

    def addNetwork(self, faces):
        faces = "".join(faces.split())
        if faces not in self.faces:
            self.faces.append(faces)

    def addParam(self, param):
        param = cleanCell(param) 
        if param not in self.param:
            self.param.append(param)

    def addDevOp(self, dev_op_code):
        dev_op_code = cleanCell(dev_op_code)
        if dev_op_code not in self.dev_op:
            self.dev_op.append(dev_op_code)

    def validate(self):
        if not validateFlag:
            return True, ""
        msgs = []
        if len(self.model) == 0:
            msg = 'router {} lacks model description'.format(self.name)
            msgs.append(msg)

        if len(modelDict) > 0 and len(self.model) > 0 and self.model not in modelDict['Router']:
            msg = 'router {} model {} not recognized from devDesc file'.format(self.name, self.model)

        for faces in self.faces:
            if faces.find(',') > -1:
                net, intrfcType = faces.split(',')
            else:
                net = faces
                intrfcType = ''
            net = "".join(net.split())
 
            if net not in networkNames:
                msg = 'router {} declares facing unknown network {}'.format(self.name, net)
                msgs.append(msg)
       
            if len(intrfcType) > 0 and not intrfcType in intrfcTypeDict:
                msg = f"router {self.name} declares using interface with unknown type {intrfcType}"
                msgs.append(msg)
 
        if len(msgs) > 0:
            return False, '\n'.join(msgs)

        return True, ""

    def repDict(self):
        rd = {'name': self.name, 'groups': self.groups, 'model': self.model, 
            'interfaces': self.intrfcs, 'param': self.param, 'dev_op': self.dev_op}

        return rd

    def attrbDict(self):
        rad = {'name': self.name, 'groups': self.groups, 'model': self.model}
        return rad

class Endpt:
    def __init__(self, row): 
        global devType
        self.name = rtnCell(row, endptIdx, endptReq, 'name')
        self.model = rtnCell(row, endptIdx, endptReq, 'model')
        self.cores = rtnCell(row, endptIdx, endptReq, 'cores')
        self.devType = 'Endpt'
        self.accel = [] 
        self.groups = []
        self.faces = []
        self.intrfcs = []
        self.param = []
        self.netRef = {}

        endptNames[self.name] = self
        devNames[self.name] = self

        devType[self.model] = 'Endpt'

    def addGroup(self, groupName):
        groupName = cleanCell(groupName)
        if groupName not in self.groups:
            self.groups.append(groupName)

    def addIntrfc(self, intrfc):
        self.intrfcs.append(intrfc)

    def addNetwork(self, faces):
        faces = "".join(faces.split())
        if faces not in self.faces:
            self.faces.append(faces)

    def addAccel(self, accelCode):
        accelCode = cleanCell(accelCode)
        if accelCode not in self.accel:
            self.accel.append(accelCode) 

    def addParam(self, param):
        param = cleanCell(param) 
        if param not in self.param:
            self.param.append(param)

    def validate(self):
        if len(self.cores)==0:
            self.cores = 1
        elif validateFlag and (not self.cores.isdigit() or int(self.cores) < 1):
            msg = 'endpoint {} number of cores {} not positive integer'.format(self.name, self.cores)
            msgs.append(msg)
        elif validateFlag:
            self.cores = int(self.cores)

        if not validateFlag:
            return True, ""

        msgs = []
        if len(self.model) == 0:
            msg = 'endpoint {} lacks model description'.format(self.name)
            msgs.append(msg)


        if len(modelDict) > 0 and len(self.model) > 0 and self.model not in modelDict['CPU']:
            msg = 'endpoint {} model {} not recognized from devDesc file'.format(self.name, self.model)
            msgs.append(msg)

        for net in self.faces:
            net = "".join(net.split())
            if net.find(',') > 0:
                net, intrfcType = net.split(',')
            else:
                intrfcType = ''

            net = "".join(net.split())

            if net not in networkNames:
                msg = 'endpoint {} declares facing unknown network {}'.format(self.name, net)
                msgs.append(msg)

            if len(intrfcType) >0 and intrfcType not in intrfcTypeDict:
                msg = f"endpoint {self.name} declares using interface of unknown type {intrfcType}"
                msgs.append(msg)
        
        if len(msgs) > 0:
            return False, '\n'.join(msgs)

        return True, ""

    def repDict(self):
        rd = {'name': self.name, 'groups': self.groups, 'model': self.model, 'cores': int(self.cores), \
                'accel': self.accel, 'interfaces': self.intrfcs, 'param': self.param}

        return rd

    def repDesc(self):
        rd = {'name': self.name, 'model': self.model, 'cores': int(self.cores), 'accel': self.accel}
        return rd

    def attrbDict(self):
        rad = {'name': self.name, 'groups': self.groups, 'model': self.model}
        return rad

class IntrfcType:
    def __init__(self, row):
        self.intrfctype = "".join(rtnCell(row, intrfcIdx, intrfcReq, 'type'))
        self.ingressfunc = [] 
        self.egressfunc = []
        self.param = []
        intrfcTypeDict[self.intrfctype] = self

    def addFuncEntry(self, funcCode, ingress):
        funcCode = cleanCell(funcCode)
        if ingress and funcCode not in self.ingressfunc:
            self.ingressfunc.append(funcCode)
        elif not ingress and funcCode not in self.egressfunc:
            self.egressfunc.append(funcCode)

    def addParam(self, param):
        param = cleanCell(param) 
        if param not in self.param:
            self.param.append(param)

class Flow:
    def __init__(self, row):
        self.init = {}
        self.name = rtnCell(row, flowIdx, flowReq, 'name')
        self.srcdev = rtnCell(row, flowIdx, flowReq, 'src_endpt')
        self.dstdev = rtnCell(row, flowIdx, flowReq, 'dst_endpt') 
        self.mode   = rtnCell(row, flowIdx, flowReq, 'mode')
        self.framesize = rtnCell(row, flowIdx, flowReq, 'framesize')
        self.groups = []
        self.param = []

        self.init['name'] = self.name
        self.init['srcdev'] = self.srcdev
        self.init['dstdev'] = self.dstdev
        self.init['mode'] = self.mode
        self.init['req_rate'] = row[flowIdx['req_rate']]
        self.init['framesize'] = self.framesize

    def addGroup(self, group):
        group = cleanCell(group)
        if group not in self.groups:
            self.groups.append(group)

    def addIntrfc(self, intrfc):
        self.intrfcs.append(intrfc)

    def addParam(self, param):
        param = cleanCell(param)
        if param not in self.param:
            self.param.append(param)

    def validate(self):
        if not validateFlag:
            return True, ""

        # check that the source and destinations are known endpoints
        msgs = []
        if self.srcdev not in endptNames:
            msg = 'flow {} includes source endpoint "{}" with no definition'.format(self.name, self.srvdev)
            msgs.append(msg)

        if self.dstdev not in endptNames:
            msg = 'flow {} includes destination endpoint "{}" with no definition'.format(self.name, self.dstdev)
            msgs.append(msg)

        if self.init['mode'] not in ('pckt', 'elastic-flow', 'inelastic-flow'):
            msg = 'flow {} mode needs to be in ("pckt", "elastic-flow", "inelastic-flow")'.format(self.name)
            msgs.append(msg)
 
        try:
            fs = int(self.framesize)
            if fs < 64:
                msg = 'flow {} framesize needs to be a postive integer no smaller than 64'.format(fs)
                msgs.append(msg)
        except:
            msg = 'flow {} framesize needs to be a postive integer no smaller than 64'.format(fs)
            msgs.append(msg)

        # check that requested rate is positive number
        reqRate = self.init['req_rate'] 
        try:
            x = float(reqRate)
        except ValueError:
            msg = 'flow {} includes reqRate "{}" which is not non-negative float'.format(self.name, reqRate)
            msgs.append(msg)
        
        if len(msgs) == 0:
            return True, ""
        
        return False, "\n".join(msgs)        
 
    def repDict(self):
        if self.init['req_rate'].isnumeric(): 
            self.init['req_rate'] = float(self.init['req_rate'])
        if self.init['framesize'].isnumeric():
            self.init['framesize'] = int(self.init['framesize'])
        self.init['groups'] = self.groups

        self.init['param'] = copy.copy(self.param)

        return self.init

    def repDesc(self):
        rd = {'name': self.name, 'srcdev': self.srcdev, 'dstdev': self.dstdev}
        return rd

    def attrbDict(self):
        rad = {'name': self.name, 'srcdev': self.srcdev, 'dstdev': self.dstdev, 
            'mode': self.mode, 
            'groups': self.groups}
        return rad


def createIntrfc(srcName, intrfcType, netName, dstName, directed):
    if not directed:
        srcIntrfcName = 'intrfc@'+srcName+'->'+netName
        dstIntrfcName = 'intrfc@'+dstName+'->'+netName
    else:
        srcIntrfcName = 'intrfc@'+srcName+'->'+dstName
        dstIntrfcName = 'intrfc@'+dstName+'->'+srcName

    if srcIntrfcName in knownIntrfcs:
        intrfc = knownIntrfcs[srcIntrfcName]
        if directed:
            intrfc['direct'] = [dstIntrfcName]
        else:
            intrfc['networked'].append(dstIntrfcName)
        return intrfc

    if srcName in switchNames:
        srcDev = switchNames[srcName]
        devtype = 'Switch'
    elif srcName in routerNames:
        srcDev = routerNames[srcName]
        devtype = 'Router'
    elif srcName in endptNames:
        srcDev = endptNames[srcName]
        devtype = 'Endpt'
    else:
        print(f"Device source name {srcName} not recognize")
        exit(1)


    srcDev.faces = netName

    netMedia = networkNames[netName].mediatype

    intrfc = {}
    intrfc['name'] = srcIntrfcName
    intrfc['device'] = srcName
    intrfc['groups'] = []
    intrfc['faces'] = netName 
    intrfc['direct'] = []
    intrfc['networked'] = []
    intrfc['devtype'] = devtype
    intrfc['mediatype'] = netMedia

    if intrfcType in intrfcTypeDict:
        tmp = intrfcTypeDict[intrfcType]
        intrfc['ingressfunc'] = copy.copy(tmp.ingressfunc) 
        intrfc['egressfunc'] = copy.copy(tmp.egressfunc)
        intrfc['param'] =  copy.copy(tmp.param)

    if directed:
        dstIntrcName = 'intrfc@'+dstName+'->'+srcName
        intrfc['direct'] = [dstIntrfcName] 
    else:
        dstIntrcName = 'intrfc@'+dstName+'->'+netName
        intrfc['networked'] = [dstIntrfcName] 

    srcDev.addIntrfc(intrfc)
    intrfcList.append(intrfc)
    knownIntrfcs[srcIntrfcName] = intrfc
    return intrfc

def IntrfcAttrb(intrfc):
    # find the model of the device
    if intrfc['devtype'] == 'Switch':
        devList = switchList
    elif intrfc['devtype'] == 'Router':
        devList = routerList
    elif intrfc['devtype'] == 'Endpt':
        devList = endptList

    found = False
    for dev in devList:
        if dev.name == intrfc['device']:
            model = dev.model
            found = True
            break       

    if not found :
        print(f"expected {intrfc['devtype']} with name {intrfc['device']} to appear in device list")
        exit(1)

    ia = {'name':intrfc['name'], 'device':intrfc['device'], 'groups': intrfc['groups'], 
            'devtype': intrfc['devtype'], 
        'media': intrfc['mediatype'], 'faces': intrfc['faces']}

    if 'egressfunc' in intrfc or 'ingressfunc' in intrfc:
        egress_funcs = []
        ingress_funcs = []

        if 'egressfunc' in intrfc:
            for _, funcCode in enumerate(intrfc['egressfunc']):
                funcCheck, funcName = funcCode.split(',') 
                if funcName not in egress_funcs:
                    egress_funcs.append(funcName)
 
        if 'ingressfunc' in intrfc:
            for _, funcName in enumerate(intrfc['ingressfunc']):
                funcCheck, funcName = funcCode.split(',') 
                if funcName not in ingress_funcs:
                    ingress_funcs.append(funcName)

        ia['ingress_funcs'] = ingress_funcs
        ia['egress_funcs'] = egress_funcs
 
    return ia

def getDev(devName):
    if devName in switchNames:
        return switchNames[devName]
    elif devName in routerNames:
        return routerNames[devName]
    elif devName in endptNames:
        return endptNames[devName]
    return "" 

class Connection:
    def __init__(self, row):
        self.dev1 =  rtnCell(row, connIdx, connReq, 'device_1')
        self.dev1Intrfc = rtnCell(row, connIdx, connReq, 'intrfc_1')
        self.dev2 = rtnCell(row, connIdx, connReq, 'device_2')
        self.dev2Intrfc = rtnCell(row, connIdx, connReq, 'intrfc_2')
        self.directed = rtnCell(row, connIdx, connReq, 'directed')
        self.network = rtnCell(row, connIdx, connReq, 'network')
        self.bidirectional = rtnCell(row, connIdx, connReq, 'bidirectional')

    def createConn(self):
        directed = cnvrtBool(self.directed)
        
        if isinstance(directed, int) and directed==1:
            return self.implementConn(True)
        else: 
            return self.implementConn(False)

    def implementConn(self, directed):
        dev2IsWC = (self.dev2 == '*')
        dstList = []

        if not dev2IsWC:
            dstList.append(self.dev2)
        else:
            # get all the devices with an interface facing the stated network
            netName = self.network
            net = networkNames[netName]
            dstList.extend(net.switches)
            dstList.extend(net.routers)
            dstList.extend(net.endpts)

        dev1 = getDev(self.dev1)
        dev1Name = dev1.name

        for dstName in dstList: 
            createIntrfc(dev1Name, self.dev1Intrfc, self.network, dstName, self.dev1Intrfc)

            if self.bidirectional:
                createIntrfc(dstName, self.dev1Intrfc, self.network, dev1Name, self.dev1Intrfc)

    def addParam(self, param):
        param = cleanCell(param)
        if param not in self.param:
            self.param.append(param)

    def validate(self):
        if not validateFlag:
            return True, ""

        msgs = []
        if not validDev(self.dev1):
            msg = "connection specifies device {} which is not defined".format(self.dev1)
            msgs.append(msg)

        if not validDev(self.dev2):
            msg = "connection specifies device {} which is not defined".format(self.dev2)
            msgs.append(msg)

        # check that the devices are included in the same network

        shared, _ = sharedNetwork(self.dev1, self.dev2)

        if self.dev1 != "*" and self.dev2 != "*" and not shared:
            msg = "connection ({},{}) endpoints do not share a network".format(self.dev1, self.dev2)
            msgs.append(msg)

        if len(msgs) > 0:
            return False, '\n'.join(msgs)

        return True, ""


def empty(row):
    for cell in row:
        if len(cell)>0:
            return False
    return True

def unnamed(row):
    cell = row[0]
    if (cell.find('Unnamed') > -1  or cell.find('UnNamed') > -1 or cell.find('unnamed') > -1) :
        return True
    return False

def print_err(*a) : 
    print(*a, file=sys.stderr)


# called
def validateBool(v):
    if isinstance(v, int) and (v==0 or v==1):
        return True, ""

    if isinstance(v, str) and v.startswith('@'):
        return True, ""

    if isinstance(v, str) and v.startswith('$'):
        return True, ""

    if isinstance(v, str) and len(v) == 0:
        return True, ""

    if v in ('TRUE','True','true','T','t','1', 1):
        return True, ""
    if v in ('FALSE','False','false','F','f','0', 0):
        return True, ""
    return False, "error in boolean variable"

def cnvrtBool(v):
    if isinstance(v, int) and (v==0 or v==1):
        return v

    if isinstance(v, str) and v.startswith('@'):
        return v

    if isinstance(v, str) and v.startswith('$'):
        return v

    if isinstance(v, str) and len(v) == 0:
        return 0

    if v in ('TRUE','True','true','T','t','1', 1):
        return 1
    if v in ('FALSE','False','false','F','f','0', 0):
        return 0

    return v 

def validDev(devName):
    return devName in switchNames or devName in routerNames or devName in endptNames or devName == "*"

def validateNetworks():
    if not validateFlag:
        return True, ""

    # check that all networks have unique names
    netnames = {}
    msgs = []
    for net in networkList:
        if net.name in netnames:
            msg = 'network name {} duplicated'.format(net.name)
            msgs.append(msg)
        netnames[net.name] = True

        valid, msg = net.validate()
        if not valid:
            msgs.append(msg)

    if len(msgs) > 0:
        return False, '\n'.join(msgs)

    return True, ""


def validateSwitches():
    # check that all switches have unique names
    if not validateFlag:
        return True, ""

    switchnames = {}
    msgs = []
    for swtch in switchList:
        if swtch.name in switchnames:
            msg = 'switch name {} duplicated'.format(swtch.name)
            msgs.append(msg)

        switchnames[swtch.name] = True 

        valid, msg = swtch.validate()
        if not valid:
            msgs.append(msg)

    if len(msgs) > 0:
        return False, '\n'.join(msgs)

    return True, ""

def validateRouters():
    if not validateFlag:
        return True, ""

    # check that all routers have unique names
    routernames = {}
    msgs = []
    for rtr in routerList:
        if rtr.name in routernames:
            msg = 'router name {} duplicated'.format(rtr.name)
            msgs.append(msg)
        routernames[rtr.name] = True 

        valid, msg = rtr.validate()
        if not valid:
            msgs.append(msg)

    if len(msgs) > 0:
        return False, '\n'.join(msgs)

    return True, ""

def validateEndpts():
    if not validateFlag:
        return True, ""

    # check that all endpts have unique names
    endptnames = {}
    msgs = []
    for endpt in endptList:
        if endpt.name in endptnames:
            msg = 'endpt name {} duplicated'.format(endpt.name)
            msgs.append(msg)

        endptnames[endpt.name] = True 

        valid, msg = endpt.validate()
        if not valid:
            msgs.append(msg)

    if len(msgs) > 0:
        return False, '\n'.join(msgs)

    return True, ""

def validateFlows():
    if not validateFlag:
        return True, ""

    msgs = []
    for flow in flowList:
        valid, msg = flow.validate()
        if not valid:
            msgs.append(msg)

    if len(msgs) > 0:
        return False, '\n'.join(msgs)

    return True, ""

def validateConnections():
    # check that all connections are unique in naming endpoints.
    # connections assumed to be symmetric
    #
    if not validateFlag:
        return True, ""

    msgs = []
    pairs = {}

    for conn in connectionsList:
        valid, msg = conn.validate()
        if not valid:
            msgs.append(msg)

    if len(msgs) > 0:
        return False, '\n'.join(msgs)

    return True, ""

def validateNames():
    if not validateFlag:
        return True, ""
    msgs = []
    for net in networkNames:
        if net in switchNames or net in routerNames or net in endptNames:
            msg = 'network name {} duplicated in devices'.format(net)
            msgs.append(msg)

    for swtch in switchNames:
        if swtch in routerNames or swtch in endptNames:
            msg = 'switch name {} duplicated in devices'.format(swtch)
            msgs.append(msg)

    for router in routerNames:
        if router in endptNames:
            msg = 'router name {} duplicated in devices'.format(router)
            msgs.append(msg)

    if len(msgs) > 0:
        return False, '\n'.join(msgs)

    return True, ""

def sharedNetwork(dev1, dev2):
    shared = []
    errs = 0
    msgs = []
    if dev1 not in devNames:
        errs += 1
        msgs.append('dev name {} not recognized in topology'.format(dev1))

    if dev2 not in devNames:
        errs += 1
        msgs.append('dev name {} not recognized in topology'.format(dev2))

    if errs > 0:
        return False, '\n'.join(msgs) 

    dev1Inst = devNames[dev1]
    dev2Inst = devNames[dev2]
    
    for net1 in dev1Inst.netRef:
        for net2 in dev2Inst.netRef:
            if net1==net2:
                shared.append(net1)
                
    return len(shared) > 0, shared


def discoverRefNetworks():
    msgs = []

    # tag the endpoints listed for a network as referencing it
    for net in networkList:
        for endpt in net.endpts:
            if endpt not in endptNames:
                msg = 'definition of endpoint {}, listed in network {} list'.format(endpt, net.name)
                msgs.append(msg)
            else: 
                endptNames[endpt].netRef[net.name] = True

        for swtch in net.switches:
            if swtch not in switchNames:
                msg = 'missing definition of switch {}, listed in network {} list'.format(swtch, net.name)
                msgs.append(msg)
            else:
                switchNames[swtch].netRef[net.name] = True

        for router in net.routers:
            if router not in routerNames:
                msg = 'missing definition of router {}, listed in network {} list'.format(router, net.name) 
                msgs.append(msg)
            else:
                routerNames[router].netRef[net.name] = True

    if len(msgs) > 0:
        return False, '\n'.join(msgs)
    return True, ""
 
def directoryAccessible(path):
    """
    Checks if a directory is accessible.

    Args:
        path: The path to the directory.

    Returns:
        True if the directory is accessible, False otherwise.
    """
    try:
        os.access(path, os.R_OK)
    except OSError:
        return False
    else:
        return True
 
 
def main():
    global endptList, networkList, switchList, routerList, flowList, validateFlag, modelDict 

    parser = argparse.ArgumentParser()
    parser.add_argument(u'-name', metavar = u'name of system', dest=u'name', required=True)
    parser.add_argument(u'-validate', action='store_true', required=False)
    parser.add_argument(u'-csvDir', metavar = u'directory where csv file is found', dest=u'csvDir', required=True)
    parser.add_argument(u'-yamlDir', metavar = u'directory where results are stored', dest=u'yamlDir', required=True)
    parser.add_argument(u'-descDir', metavar = u'directory where auxilary descriptions are stored', 
            dest=u'descDir', required=True)

    # csv input file
    parser.add_argument(u'-csvIn', metavar = u'input csv file name', dest=u'csv_input', required=True)

    # input file, json, map of cpu, switch, router, and accelerator models extracted
    # from execution timing tables, dictionary key is device type, value is list of models known
    # for that device type
    parser.add_argument(u'-modelDescIn', metavar = u'input file of models of computation devices', dest=u'modelDescIn', required=True)

    # results file in the format of topo.yaml
    parser.add_argument(u'-topoOut', metavar = u'output topo file name', dest=u'topo_results', required=True)

    # description file, json, of list of cpu descriptions : topo name, model, cores, accel  dict
    parser.add_argument(u'-cpuDescOut', metavar = u'output file of cpu description', dest=u'cpuDescOut', required=True)

    # description file, json, of list of object names and groups
    parser.add_argument(u'-attrbDescOut', metavar = u'file of object attribue descriptions', dest=u'attrbDescOut', required=True)

    cmdline = sys.argv[1:]
    if len(sys.argv) == 3 and sys.argv[1] == "-is":
        cmdline = []
        with open(sys.argv[2],"r") as rf:
            for line in rf:
                line = line.strip()
                if len(line) == 0 or line.startswith('#'):
                    continue
                cmdline.extend(line.split()) 

    args = parser.parse_args(cmdline)

    topoName  = args.name
    csvDir = args.csvDir
    yamlDir = args.yamlDir
    descDir = args.descDir

    validateFlag = args.validate
 
    # make sure we have access to these wiredories
    test_dirs = (csvDir, yamlDir, descDir)

    errs = []
    for tdir in test_dirs:
        if not os.path.isdir(tdir):
            errs.append('directory {} does not exist'.format(tdir))
        elif not directoryAccessible(tdir):
            errs.append('directory {} is not accessible'.format(tdir))

    if len(errs) > 0:
        for msg in errs:
            print(msg)
        exit(1)        

    csv_input_file = os.path.join(csvDir, args.csv_input)
    topo_results_file = os.path.join(yamlDir, args.topo_results)
    modelDescIn_file = os.path.join(descDir, args.modelDescIn)
    cpuDescOut_file   = os.path.join(descDir, args.cpuDescOut)
    attrbDescOut_file = os.path.join(descDir, args.attrbDescOut)
    intrfcDescOut_file = os.path.join(descDir, "intrfcDesc.json")

    # test the input files
    test_inputs = (csv_input_file, modelDescIn_file)

    for file in test_inputs:
        if not os.path.isfile(file):
            errs.append('input file {} does not exist'.format(file))
    if len(errs) > 0:
        for msg in errs:
            print(msg)
        exit(1)        

    # get the models description
    with open(modelDescIn_file, 'r') as rf:
        modelDict = json.load(rf)

    networks = False
    switches = False
    routers  = False
    endpoints = False
    connections = False
    flows = False
 
    msgs = []
    with open(csv_input_file, newline='') as rf:
        csvrdr = csv.reader(rf)
        for raw in csvrdr:
            row = []
            for v in raw:
                #row.append(''.join(v.split()))
                row.append(v.strip())

            if empty(row):
                continue

            if unnamed(row):
                continue

            if row[0].find('#') != -1:
                continue

            row = cleanRow(row)

            matchCode = "None"
            rowTypes = ('Network', 'Switch', 'Router', 'Endpoint', 'Interface', 
                'Connection', 'Flow')

            for rowtype in rowTypes:
                firstCell = row[0].strip()
                if firstCell.startswith(rowtype):
                    matchCode = rowtype 

            if matchCode == "Network": 
                    networks = True
                    switches = False
                    routers  = False
                    endpoints = False
                    interfaces = False
                    connections = False
                    flows = False
                    transition = True
                    maxCols = len(netKeys)
                    continue

            elif matchCode == "Switch": 
                    networks = False
                    switches = True
                    routers  = False
                    endpoints = False
                    interfaces = False
                    connections = False
                    flows = False
                    transition = True
                    maxCols = len(devKeys)
                    continue

            elif matchCode == "Router": 
                    networks = False
                    switches = False
                    routers  = True
                    endpoints = False
                    interfaces = False
                    connections = False
                    flows = False
                    transition = True
                    maxCols = len(devKeys)
                    continue

            elif matchCode == "Endpoint": 
                    networks = False
                    switches = False
                    routers  = False
                    endpoints = True
                    interfaces = False
                    connections = False
                    flows = False
                    transition = True
                    maxCols = len(endptKeys)
                    continue


            elif matchCode == "Connection": 
                    networks = False
                    switches = False
                    routers  = False
                    endpoints = False
                    interfaces = False
                    connections = True
                    flows = False
                    transition = True 
                    maxCols = len(connKeys)
                    continue

            elif matchCode == "Interface": 
                    networks = False
                    switches = False
                    routers  = False
                    endpoints = False
                    interfaces = True
                    connections = False
                    flows = False
                    transition = True
                    maxCols = len(intrfcKeys)
                    continue

            elif matchCode == "Flow": 
                    networks = False
                    switches = False
                    routers  = False
                    endpoints = False
                    connections = False
                    interfaces = False
                    flows = True 
                    transition = True
                    maxCols = len(flowKeys)
                    continue

            row = row[:maxCols]

            if networks:
                if transition and len(row[0]) == 0:
                    continue

                if transition:
                    findIdxes(row, netKeys, netIdx, netReq, False)
                    transition = False
                    continue

                # if the first line of the network create
                # an instance of the network class
                if len(rtnCell(row, netIdx, netReq, 'name')) > 0:
                    networkList.append(Network(row))

                swtch = rtnCell(row, netIdx, netReq, 'switches')
                if len(swtch) > 0:
                    networkList[-1].addSwitch(swtch)
     
                endpt = rtnCell(row, netIdx, netReq, 'endpoints')
                if len(endpt) > 0:
                    networkList[-1].addEndpt(endpt)

                router = rtnCell(row, netIdx, netReq, 'routers')
                if len(router) > 0:
                    networkList[-1].addRouter(router)

                group = rtnCell(row, netIdx, netReq, 'groups')
                if len(group) > 0:
                    networkList[-1].addGroup(group)

                param  = rtnCell(row, netIdx, netReq, 'param')
                if len(param) > 0:
                    networkList[-1].addParam(param)

                continue

            if switches:
                if transition and len(row[0]) == 0:
                    continue

                if transition:
                    findIdxes(row, devKeys, switchIdx, switchReq, False)
                    transition = False
                    continue

                if len(rtnCell(row, switchIdx, switchReq, 'name')) > 0:
                    switchList.append(Switch(row))
            
                group = rtnCell(row, switchIdx, switchReq, 'groups')
                if len(group) > 0:
                    switchList[-1].addGroup(group)
               
                param  = rtnCell(row, switchIdx, switchReq, 'param')
                if len(param) > 0:
                    switchList[-1].addParam(param)

                continue

            if routers:
                if transition and len(row[0]) == 0:
                    continue

                if transition:
                    findIdxes(row, devKeys, routerIdx, routerReq, False)
                    transition = False
                    continue

                if len(rtnCell(row, routerIdx, routerReq, 'name')) > 0:
                    routerList.append(Router(row))
            
                group = rtnCell(row, routerIdx, routerReq, 'groups')
                if len(group) > 0:
                    routerList[-1].addGroup(group)

                param  = rtnCell(row, routerIdx, routerReq, 'param')
                if len(param) > 0:
                    routerList[-1].addParam(param)

                continue

            if endpoints:
                if transition and len(row[0]) == 0:
                    continue

                if transition:
                    findIdxes(row, endptKeys, endptIdx, endptReq, False)
                    transition = False
                    continue

                if len(rtnCell(row, endptIdx, endptReq, 'name')) > 0:
                    endptList.append(Endpt(row))

                group = rtnCell(row, endptIdx, endptReq, 'groups')
                if len(group) > 0:
                    endptList[-1].addGroup(group)
               
                accelCode = rtnCell(row, endptIdx, endptReq, 'accel')
                if len(accelCode) > 0:
                    endptList[-1].addAccel(accelCode)
 
                param   = rtnCell(row, endptIdx, endptReq, 'param')
                if len(param) > 0:
                    endptList[-1].addParam(param)
 
                continue

            if interfaces:
                if transition and len(row[0]) == 0:
                    continue

                if transition:
                    findIdxes(row, intrfcKeys, intrfcIdx, intrfcReq, False)
                    transition = False
                    continue

                if len(rtnCell(row, intrfcIdx, intrfcReq, 'type')) > 0:
                    intrfcTypeList.append(IntrfcType(row))

                ingress_func = rtnCell(row, intrfcIdx, intrfcReq, 'ingress_func')
                if len(ingress_func) > 0:
                    intrfcTypeList[-1].addFuncEntry(ingress_func, True)

                egress_func = rtnCell(row, intrfcIdx, intrfcReq, 'egress_func')
                if len(egress_func) > 0:
                    intrfcTypeList[-1].addFuncEntry(egress_func, False)

                param  = rtnCell(row, intrfcIdx, intrfcReq, 'param')
                if len(param) > 0:
                    intrfcTypeList[-1].addParam(param)

                continue

            if connections:
                if transition and len(row[0]) == 0:
                    continue

                if transition:
                    findIdxes(row, connKeys, connIdx, connReq, False)
                    transition = False
                    continue

                if len(rtnCell(row, connIdx, connReq, 'device_1')) > 0:
                    connectionsList.append(Connection(row))

            if flows:
                if transition and len(row[0]) == 0:
                    continue

                if transition:
                    findIdxes(row, flowKeys, flowIdx, flowReq, False)
                    transition = False
                    continue

                if len(rtnCell(row, flowIdx, flowReq, 'name')) > 0:
                    flowList.append(Flow(row))

                group = rtnCell(row, flowIdx, flowReq, 'groups')
                if len(group) > 0: 
                    flowList[-1].addGroup(group)

                param  = rtnCell(row, flowIdx, flowReq, 'param')
                if len(param) > 0:
                    flowList[-1].addParam(param)

            continue

    msgs = []
    valid, msg = validateNetworks()
    if not valid:
        msgs.append(msg)

    valid, msg = validateSwitches()
    if not valid:
        msgs.append(msg)

    valid, msg = validateRouters()
    if not valid:
        msgs.append(msg)

    valid, msg = validateEndpts()
    if not valid:
        msgs.append(msg)

    valid, msg = validateFlows()
    if not valid:
        msgs.append(msg)

    valid, msg = discoverRefNetworks() 
    if not valid:
        msgs.append(msg)

    valid, msg = validateConnections()
    if not valid:
        msgs.append(msg)

    valid, msg = validateNames()
    if not valid:
        msgs.append(msg)

    if len(msgs) > 0:
        for msg in msgs:
            msg.replace('\n','')
            print_err(msg)
        exit(1)

    # create connections
    for conn in connectionsList:
        conn.createConn()

    rtn = {'networks': [], 'routers': [], 'switches': [], 'endpts': [], 'flows': [], 'name': topoName}

    for netDict in networkList:
        rtn['networks'].append(netDict.repDict())

    for rtrDict in routerList:
        rtn['routers'].append(rtrDict.repDict())

    for swtchDict in switchList:
        rtn['switches'].append(swtchDict.repDict())

    for endptDict in endptList:
        rtn['endpts'].append(endptDict.repDict())

    for flowDict in flowList:
        rtn['flows'].append(flowDict.repDict())

    with open(topo_results_file, 'w') as wf:
        yaml.dump(rtn, wf)

    desc = []
    for endpt in endptList:
        desc.append(endpt.repDesc())

    with open(cpuDescOut_file, 'w') as wf:
        json.dump(desc, wf)

    # create the objAttrib dictionary
    ad = {'Network': [], 'Switch': [], 'Router' :[], 'Endpoint': [], 'Flow': [], 'Interface' :[]}
    for net in networkList:
        ad['Network'].append(net.attrbDict()) 

    for switch in switchList:
        ad['Switch'].append(switch.attrbDict()) 

    for router in routerList:
        ad['Router'].append(router.attrbDict()) 

    for endpt in endptList:
        ad['Endpoint'].append(endpt.attrbDict())

    for flow in flowList:
        ad['Flow'].append(flow.attrbDict())

    for intrfc in intrfcList:
        ad['Interface'].append(IntrfcAttrb(intrfc)) 

    with open(attrbDescOut_file, 'w') as wf:
        json.dump(ad, wf)

    with open(intrfcDescOut_file, "w") as wf:
        json.dump(ad['Interface'], wf)


def cleanRow(row):
    rtn = []
    poundSeen = False
    for r in row:
        if r.startswith('#!') or poundSeen:
            r = ''                     
        elif len(rtn) > 0 and r.startswith('#'):
            r = '' 
            poundSeen = True

        rtn.append(r)

    return rtn

if __name__ == '__main__':
    main()


