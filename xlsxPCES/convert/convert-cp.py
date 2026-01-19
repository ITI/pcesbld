#!/usr/bin/env python

import csv
import pdb
import yaml
import json
import sys
import os
import argparse
import ipaddress
import copy

# Globals
funcInstByName = {}
cmpPtnInstDict = {}
cmpPtnInstByName = {}
sysCP = {}
cpnames = []
cptypes = {}
initClassDict = {}
cpFuncs = {}
cpInstDict = {}
cpMC = {}
edgeMsg = {}

# mcodes = {"processPckt":["default","processOp"], "finish":["default","finishOp"], "measure":["default","measure"], 
#    "srvRsp":["default"], "srvReq":["default", "request","return"], "transfer":["default"], "authReq":["default"], 
#    "bckgrndLd":[], "transfer":[], "streamsrc":[], "streamdst":[], "metadata":[]}

mcodes = {"processPckt":["default","processOp"], "finish":["default","finishOp"], "measure":["default","measure"], 
    "srvRsp":["default"], "srvReq":["default", "request","return"], "transfer":["default"], 
    "transfer":[], "metadata":[]}

messages = {}
classFuncs = {}
srvOpDict = {}

validateFlag = True

allOps = []

patternDict = {} 
connectionList = []

cmpptnDesc = {}

#pcesFuncClasses = ('srvReq', 'srvRsp', 'measure', 'start', 'feed', 'finish', 'bckgrndLd', 
#                        'processPckt', 'transfer', 'streamsrc', 'streamdst', 'metadata')

pcesFuncClasses = ('srvReq', 'srvRsp', 'measure', 'start', 'feed', 'finish', 'bckgrndLd', 
                        'processPckt', 'transfer', 'metadata')
TimingCodeFuncs = []

width = 0

ptnIdx = {}
ptnKeys = ('cmpptn','type','func_label_class', 'srv_label_op')
ptnReq = ('cmpptn', 'func_label_class')

width = max(width, len(ptnKeys))


connIdx = {}
connKeys = ('src_cmpptn', 'src_label', 'dst_cmpptn', 'dst_label','msg_type')
connReq = ('src_cmpptn', 'src_label', 'dst_cmpptn', 'dst_label','msg_type')
width = max(width, len(connKeys))

classDict = {}

srvReqIdx = {}
srvReqKeys = ('cmpptn','label','trace','msg2mc', 'srv_cp', \
    'srv_label', 'srv_op', 'rsp_op','groups','msg2msg','param')
srvReqReq = ('cmpptn','label')
classDict['srvReq'] = {'keys': srvReqKeys, 'idx': srvReqIdx , 'req':srvReqReq }
width = max(width, len(srvReqKeys)+1)

srvRspIdx = {}
srvRspKeys = ('cmpptn','label','timing', 'direct_prefix', \
        'trace', 'msg2mc','groups','param')
srvRspReq = ('cmpptn','label')
classDict['srvRsp'] = {'keys': srvRspKeys, 'idx': srvRspIdx, 'req': srvRspReq }
width = max(width, len(srvRspKeys)+1)

measureIdx = {}
measureKeys = ('cmpptn', 'label', 'msr_name', 'msr_op', 'trace', 'msg2mc', \
        'groups', 'param')
measureReq = ('cmpptn', 'label', 'msr_name', 'msr_op') 
classDict['measure'] = {'keys': measureKeys, 'idx': measureIdx, 'req': measureReq }
width = max(width, len(measureKeys)+1)

startIdx = {}
startKeys = ('cmpptn', 'label', 'pckt_len', 'msg_len', 'msg_type', 'srt_time', 'data', \
'trace', 'groups', 'param')
startReq = ('cmpptn', 'label', 'pckt_len', 'msg_len', 'msg_type', 'srt_time')
classDict['start'] = {'keys': startKeys, 'idx': startIdx, 'req': startReq }
width = max(width, len(startKeys)+1)

finishIdx = {}
finishKeys = ('cmpptn', 'label', 'trace', 'msg2mc', 'data', 'groups', 'param')
finishReq = ('cmpptn', 'label')
classDict['finish'] = {'keys': finishKeys, 'idx': finishIdx, 'req': finishReq }
width = max(width, len(finishKeys)+1)


processPcktIdx = {}
processPcktKeys = ('cmpptn', 'label', 'timing', 'trace', 'msg2mc', \
    'accel_name', 'msg2msg', 'groups', 'param')
processPcktReq = ('cmpptn', 'label','timing')
classDict['processPckt'] = {'keys': processPcktKeys, 'idx': processPcktIdx, 'req': processPcktReq }

width = max(width, len(processPcktKeys)+1)

transferIdx = {}
transferKeys = ('cmpptn', 'label', 'carried', 'xcp', 'xlabel', 'xmsg_type', 'trace', 'msg2mc', \
    'groups', 'param')
transferReq = ('cmpptn', 'label', 'carried', 'xcp', 'xlabel', 'xmsg_type')
classDict['transfer'] = {'keys': transferKeys, 'idx': transferIdx, 'req': transferReq }
width = max(width, len(transferKeys)+1)

feedIdx = {}
feedKeys = ('cmpptn', 'label', 'src_ip', 'dst_ip', 'msg_type', 'data', 'trace', 'groups', 'param')
feedReq = ('cmpptn', 'label', 'src_ip', 'dst_ip', 'msg_type') 
classDict['feed'] = {'keys': feedKeys, 'idx': feedIdx, 'req': feedReq }
width = max(width, len(feedKeys)+1)

metaIdx = {}
metaKeys = ('cmpptn', 'label', 'remove', 'add_data', 'trace', 'groups', 'param')
metaReq = ('cmpptn', 'label')
classDict['metadata'] = {'keys': metaKeys, 'idx': metaIdx, 'req': metaReq }
width = max(width, len(metaKeys)+1)

class FuncEdge:
    def __init__(self, cp, label, msgType):
        self.cp = cp
        self.label = label
        self.msgType = msgType
        
class FuncInst:
    def __init__(self, cmpPtnName, className, funcName):
        self.cmpPtnName = cmpPtnName
        self.fnclassName = className
        self.funcName  = funcName
        self.inEdges = []
        self.outEdges = []
 
    def addInEdge(self, cp, label, msgType):
        self.inEdges.append(FuncEdge(cp,label, msgType))
 
    def addOutEdge(self, cp, label, msgType):
        self.outEdges.append(FuncEdge(cp,label, msgType))

    def msgOnInEdge(self, msgType):
        # response functions can be called without an in edge
        if self.fnclassName == 'srvRsp':
            return True, ""

        for edge in self.inEdges:
            if edge.msgType == msgType or msgType == "default":
                return True, ""
        return False, 'expected msg with type "{}" on cp "{}" function "{}" inedge'.format(msgType, \
            self.cmpPtnName, self.funcName)

    def validate(self):
        if not validateFlag:
            return True, ""

        # no validation to be done on function name 
        if self.fnclassName in pcesFuncClasses:
            return True, ""
        return False, 'in ({},{}).funcInst.validate function class "{}" not observed in pces'.format(
            self.cmpPtnName, self.funcName, self.fnclassName)
  
class CmpPtnInst:
    def __init__(self, name, cpType):
        self.name = name
        self.cpType = cpType
        self.funcInstList = []
        self.services = []

        cmpPtnInstDict[name] = self
        funcInstByName[name] = {}
        cmpPtnInstByName[name] = self

    def addFunc(self, func):
        self.funcInstList.append(func)  
        funcInstByName[self.name][func.funcName] = func
 
    def addService(self, srvLabel, srvOp):
        srvCode = self.name+','+srvLabel+','+srvOp
        self.services.append(srvCode)
        srvOpDict[srvOp] = True

    def validate(self):
        if not validateFlag:
            return True, ""
        msgs = []
        for func in self.funcInstList:
            validated, msg = func.validate()
            if not validated:
                msgs.append(msg)

        # check that function labels are not duplicated
        funcHere = {}
        for func in self.funcInstList:
            if func.funcName in funcHere:
                msgs.append('duplicated function "{}" in declaration of CP "{}"'.format(func.funcName, self.name))

        if len(self.services) > 0:
            # check that function codes for service are present
            #for _, srvFuncName in self.services.items():
            for _, srvCode in enumerate(self.services):
                found = False
                pieces = srvCode.split(',')
                srvCPName = srvPair[0]
                srvFuncName = srvPair[1]
                if len(srvCPName) == 0:
                    srvCPName = self.name
                    for func in self.funcInstList:
                        if func.funcName == srvFuncName:
                            found = True
                            break
                else:
                    if srvCPName not in cmpPtnInstByName:
                        msg = 'service CP name "{}" not found in system model'.format(srvCPName)
                        msgs.append(msg)
                    else:
                        cpi = cmpPtnInstByName[srvCPName]
                        for func in cpi.funcInstList:
                            if func.funcName == srvFuncName:
                                found = True
                                break

                if not found:
                    msgs.append('service function "{}" expected in cp "{}"'.format(srvFuncName, srvCPName)) 

        if len(msgs) > 0:
            return False, '\n'.join(msgs)
        return True, ""
   
    def funcExists(self, fname):
        for func in self.funcInstList:
            if func.funcName == fname:
                return True,""

        return False, 'expected func "{}" within comp pattern instance "{}"'.format(fname, self.name)   

    def getFuncInst(self, fname):
        for func in self.funcInstList:
            if func.funcName == fname:
                return func
       
        return None

    def repDict(self):
        sd = {'cptype': self.cpType , 'name': self.name, 'funcs': [], 'edges': [],  \
                    'extedges':[], 'services': []}

        for func in self.funcInstList:
            fd = {'class': func.fnclassName, 'label': func.funcName}
            sd['funcs'].append(fd)

        for _, srvCode in enumerate(self.services):
            sd['services'].append(srvCode) 
            #sd['services'][key] = {'cp': value[0], 'label':value[1]}

        # go through all the edges listed in connectionsList and pick out those have this comp pattern as source
        for conn in connectionList:
            if conn.srcCP != self.name:
                continue

            edge = {'srccp': conn.srcCP, 'dstcp': conn.dstCP, 'srclabel': conn.srcLabel, 'dstlabel': conn.dstLabel, \
                        'msgtype': conn.msgType}

            if conn.dstCP == conn.srcCP:
                sd['edges'].append(edge)
            else:
                sd['extedges'].append(edge)

        return sd

    def repFuncs(self):
        dd = []
        for func in self.funcInstList:
            dd.append(func.funcName)

        return dd

class Pattern():
    def __init__(self, row):
        self.cmpPtnName  = rtnCell(row, ptnIdx, ptnReq, 'cmpptn')
        self.cmpPtnType  = rtnCell(row, ptnIdx, ptnReq, 'type')
    
    def addFunc(self, func_label_class):
        func_label  = "".join(func_label_class.split())
        pieces = func_label.split(',')
        if len(pieces) != 2:
            print(f"pattern function/label/class cell {func_label} not properly formatted")
            exit(1)

        funcLabel = pieces[0].strip()
        funcClass = pieces[1].strip()
      
        # cmpPtn may have a list of functions, we build the class instance only the first time
        if len(funcLabel) > 0 and self.cmpPtnName not in cmpPtnInstDict:
            cpi = CmpPtnInst(self.cmpPtnName, self.cmpPtnType)
            cmpPtnInstDict[self.cmpPtnName] = cpi

        # add the function described in the row
        if len(funcLabel) > 0:
            cmpPtnInstDict[self.cmpPtnName].addFunc( FuncInst(self.cmpPtnName, funcClass, funcLabel) )

    def addService(self, srv_label_op):
        code = "".join(srv_label_op.split())
        pieces = tmp.split(',')
        if len(pieces) != 2:
            print(f"pattern srv code cell {code} not properly formatted")
            exit(1)
    
        srv_label = pieces[0]
        srv_op = pieces[1]

        # cmpPtn may have a list of functions, we build the class instance only the first time
        if len(srv_label) > 0 and self.cmpPtnName not in cmpPtnInstDict:
            cpi = CmpPtnInst(self.cmpPtnName, self.cmpPtnType)
            cmpPtnInstDict[self.cmpPtnName] = cpi

        # add the function described in the row
        if len(srv_label) > 0 and len(srv_op) > 0:
            cmpPtnInstDict[self.cmpPtnName].addService(srv_label, srv_op)

class Connection():
    def __init__(self, row):
        self.srcCP = rtnCell(row, connIdx, connReq, 'src_cmpptn')
        self.dstCP = rtnCell(row, connIdx, connReq, 'dst_cmpptn')
        self.srcLabel = rtnCell(row, connIdx, connReq, 'src_label')
        self.dstLabel = rtnCell(row, connIdx, connReq, 'dst_label')
        self.msgType  = rtnCell(row, connIdx, connReq, 'msg_type')

        # add the in and out edges to the functions
        msgs = []
        
        srccp_present = (self.srcCP=="*") or (self.srcCP in funcInstByName)
        if not srccp_present:
            msg = 'Connection srcCP "{}" is not defined'.format(self.srcCP)
            msgs.append(msg)
        else:
            labelpresent =  (self.srcLabel=="*") or (self.srcLabel in funcInstByName[self.srcCP])
            if not labelpresent:
                msg = 'Connection srcCP "{}" srcLabel "{}" is not defined'.format(self.srcCP, self.srcLabel)
                msgs.append(msg)
            elif self.srcCP != "*":
                src_cpfi =  funcInstByName[self.srcCP][self.srcLabel]

        dstcp_present = (self.dstCP in funcInstByName)
        if not dstcp_present:
            msg = 'Connection dstCP "{}" is not defined'.format(self.dstCP)
            msgs.append(msg)
        else:
            labelpresent =  (self.dstLabel in funcInstByName[self.dstCP])
            if not labelpresent:
                msg = 'Connection dstCP "{}" dstLabel "{}" is not defined'.format(self.dstCP, self.dstLabel)
                msgs.append(msg)
            else:
                dst_cpfi =  funcInstByName[self.dstCP][self.dstLabel]

        if len(msgs) > 0:
            for msg in msgs:
                print_err(msg)
            exit(1)
 
        # CP and lables are vetted, src_cpfi and dst_cpfi are set.

        if self.srcCP != "*": 
            src_cpfi.addOutEdge(self.dstCP, self.dstLabel, self.msgType)
        dst_cpfi.addInEdge(self.srcCP, self.srcLabel, self.msgType)

        if self.srcCP != "*":
            if self.srcCP not in messages:
                messages[self.srcCP] = {}
            messages[self.srcCP][self.msgType] = True


    def validate(self):
        if not validateFlag:
            return True, ""

        if self.srcCP != "*" and self.srcCP not in cmpPtnInstDict:
            return False, 'expected definition of comp pattern "{}"'.format(self.srcCP)

        if self.dstCP not in cmpPtnInstDict:
            return False, 'expected definition of comp pattern "{}"'.format(self.dstCP)

        msgs = [] 
        if self.srcCP != "*" and self.srcLabel != "*":
            cpi = cmpPtnInstDict[self.srcCP]  

            present, msg = cpi.funcExists(self.srcLabel)
            if not present:
                msgs.append(msg)

        cpi = cmpPtnInstDict[self.dstCP]  
        present, msg = cpi.funcExists(self.dstLabel)
        if not present:
            msgs.append(msg)

        if len(self.msgType) == 0:
            msg = 'expected message type in connection from ({}, {}) to ({}, {})'.format(
                self.srcCP, self.srcLabel, self.dstCP, self.dstLabel)   
            msgs.append(msg)

        if len(msgs) > 0:
            return False, '\n'.join(msgs)
        return True, ""

class SrvReq:
    def __init__(self, row):
        self.fnclass = 'srvreq'
        self.cmpptn = rtnCell(row, srvReqIdx, srvReqReq, 'cmpptn')
        self.label  = rtnCell(row, srvReqIdx, srvReqReq, 'label')
        self.init = {}
        self.init['trace']  = rtnCell(row, srvReqIdx, srvReqReq, 'trace')
        self.init['srvCP']  = rtnCell(row, srvReqIdx, srvReqReq, 'srv_cp')
        self.init['srvLabel']  = rtnCell(row, srvReqIdx, srvReqReq, 'srv_label')
        self.init['srvOp']  = rtnCell(row, srvReqIdx, srvReqReq, 'srv_op')
        self.init['rspOp']  = rtnCell(row, srvReqIdx, srvReqReq, 'rsp_op')
        self.init['msg2mc']  = [] 
        self.init['msg2msg'] = [] 
        self.init['groups']  = []

    def addGroup(self, groupName):
        groupName = cleanCell(groupName)
        if len(groupName)==0:
            return
        if 'groups' not in self.init:
            self.init['groups'] = []
        if groupName not in self.init['groups']:
            self.init['groups'].append(groupName)

    def addParam(self, param):
        param = cleanCell(param)
        if len(param) == 0:
            return

        if 'param' not in self.init:
            self.init['param'] = {}
        if param not in self.init['param']:
            self.init['param'].append(param)

    def addMsg2MC(self, msg2mc):
        msg2mc = cleanCell(msg2mc)
        if len(msg2mc) == 0:
            return

        if msg2mc not in self.init['msg2mc']:
            self.init['msg2mc'].append(msg2mc)

    def addMsg2Msg(self, msg2msg):
        msg2msg = cleanCell(msg2msg)
        if len(msg2msg) == 0:
            return
        if msg2msg not in self.init['msg2msg']:
            self.init['msg2msg'].append(msg2msg)
        
    def validate(self):
        if not validateFlag:
            return True, ""

        if self.cmpptn not in cmpPtnInstDict:
            msg = 'cp name "{}" in SrvReq init not recognized'.format(self.cmpptn)
            return False, msg 

        if len(self.init['srvCP']) >0  and self.init['srvCP'] not in cmpPtnInstDict:
            msg = 'service cp name "{}" in requesting function not recognized'.format(self.init['srvCP'])
            return False, msg 

        msgs = []
        if not validateBool(self.init['trace']):
            msg = 'SrvReq trace parameter "{}" needs to be a boolean'.format(self.init['trace'])
            msgs.append(msg)

        ok, msg = validateFuncInCP(self.cmpptn, self.label, self.fnclass, "srvReq init validation")
        if not ok:
            msgs.append(msg) 

        if len(msgs) == 0:
            # determine whether there is an outedge to a srvRsp function
            cpi = cmpPtnInstDict[self.cmpptn]  
            cpfi = cpi.getFuncInst(self.label)
            srvRspFound = None
            for edge in cpfi.outEdges:
                xcpi = cmpPtnInstDict[edge.cp]
                xcpfi = xcpi.getFuncInst(edge.label)
                if xcpfi.fnclassName == 'srvRsp':
                    srvRspFound = edge
                    break

            # problem if the service CP is given and there is an edge to a service function
            # but not in the CP described in srvCP
            if srvRspFound is not None and len(self.init['srvCP']) > 0 and srvRspFound.cp != self.init['srvCP']: 
                msg = 'srvReq function ("{}","{}") has conflict between srvCP and CP on edge to srvRsp function'.format(self.cmpptn, self.label)
                msgs.append(msg)

            elif srvRspFound is not None and srvRspFound.label != self.init['srvLabel'] :
                msg = 'srvReq function ("{}","{}") has conflict between srvLabel and Label on edge to srvRsp function'.format(self.cmpptn, self.label)
                msgs.append(msg)

            if srvRspFound is None: 
                # problem if no service CP given nor edge to a comp pattern that provides the service
                if len(self.init['srvOp']) == 0:
                    msg = 'srvReq function ("{}","{}") does not provide direction to a service Op'.format(self.cmpptn, self.label)
                    msgs.append(msg)


                # problem if service CP given but that CP's list of services does not include self.init['srvOp']
                srvCP = self.init['srvCP']
                srvLabel = self.init['srvLabel']

                # if exactly one or the other of the srvCP or srvLabel are empty there is a problem
                bypass = False
                if (len(srvCP) == 0 and len(srvLabel) > 0) or (len(srvCP) >0 and len(srvLabel) == 0):
                    msg = 'srvReq service specification ({}, {}) requires srvCP and srvLabel to both be empty, or both be non-empty'.format(srvCP, srvLabel)
                    msgs.append(msg)
                    bypass = True

                if not bypass and len(srvCP) > 0:
                    if not srvCP in cmpPtnInstDict:
                        msg = 'srvReq lists cmpptn srvCP "{}" that does not exist in the model'.format(srvCP)
                        msgs.append(msg)
                    else:
                        xcpi = cmpPtnInstDict[srvCP]
                        # if a source label is given check that that function is known

                        if len(srvLabel) > 0 :
                            xcpfi = xcpi.getFuncInst(srvLabel)
                            if xcpfi is None:
                                msg = 'srvReq lists srvLabel {} for cmpptn srvCP "{}" that does not exist in the model'.format(srvLabel, srvCP)
                                msgs.append(msg)
                        else:
                            # srvLabel is empty, which means we go to the services table of the srvCP
                            # only prefixes are listed in services
                            pieces = self.init['srvOp'].split('-')
                            if pieces[0] not in xcpi.services:
                                msg = 'srvReq lists srvOp prefix {} not found in the services table of server cmpptn {}'.format(pieces[0], srvCP)
                                msgs.append(msg)


        if len(msgs) > 0:
            return False, '\n'.join(msgs)
        return True, ""

    def serializeDict(self):
        self.init['trace']  = cnvrtBool(self.init['trace'])
        return self.init

class SrvRsp:
    def __init__(self, row):
        self.fnclass = 'srvrsp'
        self.cmpptn = rtnCell(row, srvRspIdx, srvRspReq, 'cmpptn')
        self.label = rtnCell(row, srvRspIdx, srvRspReq, 'label')

        self.init = {'timing': {}, 'directprefix':[], 'trace': rtnCell(row, srvRspIdx, srvRspReq, 'trace'), 'msg2mc':{}, 'groups':[] }

    def addDirectPrefix(self, prefix):
        self.init['directprefix'].append(prefix)

    def addGroup(self, groupName):
        groupName = cleanCell(groupName)
        if len(groupName)==0:
            return
        if 'groups' not in self.init:
            self.init['groups'] = []
        if groupName not in self.init['groups']:
            self.init['groups'].append(groupName)

    def addParam(self, param):
        param = cleanCell(param)
        if len(param) == 0:
            return

        if 'param' not in self.init:
            self.init['param'] = {}
        if param not in self.init['param']:
            self.init['param'].append(param)

    def addMsg2MC(self, msg2mc):
        msg2mc = cleanCell(msg2mc)
        if len(msg2mc) == 0:
            return

        if msg2mc not in self.init['msg2mc']:
            self.init['msg2mc'].append(msg2mc)

    def addMsg2Msg(self, msg2msg):
        msg2msg = cleanCell(msg2msg)
        if len(msg2msg) == 0:
            return
        if msg2msg not in self.init['msg2msg']:
            self.init['msg2msg'].append(msg2msg)
        
    def addTiming(self, timing):
        timing = cleanCell(timing)
        if timing not in self.init['timing']:
            self.init['timing'].append(timing)

    def validate(self):

        # remember this function if it has an interesting timing code dictionary
        if len(self.init['timing']) > 0:
            TimingCodeFuncs.append(self)

        if not validateFlag:
            return True, ""

        if self.cmpptn not in cmpPtnInstDict:
            print_err('cp name "{}" in SrvRsp init not recognized'.format(self.cmpptn))
            exit(1)

        msgs = []
        if not validateBool(self.init['trace']):
            msg = 'SrvRsp initialization trace parameter "{}" needs to be boolean'.format(self.init['trace'])
            msgs.append(msg)

        if not validateBool(self.init['trace']):
            msg = 'Trace in SrvRsp init not a Bool'.format(self.init['trace'])
            msgs.append(msg) 

        ok, msg = validateFuncInCP(self.cmpptn, self.label, self.fnclass, "srvRsp init validation")
        if not ok:
            msgs.append(msg)

        # the key of timing code is inbound message type
        for _, timingCode in enumerate(self.init['timing']):

            # mc is the code passed in the message selecting the service
            # fc is the lookup key 
            mc, fc = timingCode.split(',') 
            # check if timing code key is the msgType on an input edge
            # to the function being initialized.  Not necessary if
            # the function is a server (type srvRsp) and the timing
            # code is in the CP's services table

            if self.cmpptn not in cmpPtnInstByName:
                msg = 'srvRsp init cites cmpptn "{}" that does not exist'.format(self.cmpptn)
                msgs.append(msg)
            else: 
                cpi = cmpPtnInstByName[self.cmpptn]
                cpfi = cpi.getFuncInst(self.label)
                if cpfi is None:
                    msg = 'srvRsp init cites function ({},{}) that does not exist'.format(self.cmpptn, self.label)
                    msgs.append(msg)
                else: 
                    if not cpfi.fnclassName == 'srvRsp':
                        ok, msg = cpfi.msgOnInEdge(mc)
                        if not ok:
                            msgs.append(msg)

                    if fc not in allOps:
                        msg = 'expected function operation code "{}" to be found in list from function/device timing table'.format(fc)
                        msgs.append(msg)

        if len(msgs) > 0:
            return False, '\n'.join(msgs)

        return True, ""

    def repTC(self):
        rep = {} 
        rep['cmpptn'] = self.cmpptn
        rep['label'] = self.label
        rep['timing'] = []

        for entry in self.init['timing']:
            mc, tc = entry.split(',')
            if entry not in rep['timing']:
                rep['timing'].append(tc)

        self.init['cmpptn'] = self.cmpptn
        self.init['label'] = self.label
        return rep

    def serializeDict(self):
        self.init['trace'] = cnvrtBool(self.init['trace'])
        return self.init

class Measure:
    def __init__(self, row):
        self.fnclass = 'measure'
        self.cmpptn = rtnCell(row, measureIdx, measureReq, 'cmpptn')
        self.label = rtnCell(row, measureIdx, measureReq, 'label')
        msr_name = rtnCell(row, measureIdx, measureReq, 'msr_name')
        msr_op = rtnCell(row, measureIdx, measureReq, 'msr_op')
        trace = rtnCell(row, measureIdx, measureReq, 'trace')

        self.init = {'msrname': msr_name, 'msrop': msr_op, 'trace': trace, 'msg2mc': [], 'groups':[], 'param': []}

    def addGroup(self, groupName):
        groupName = cleanCell(groupName)
        if len(groupName)==0:
            return
        if 'groups' not in self.init:
            self.init['groups'] = []
        if groupName not in self.init['groups']:
            self.init['groups'].append(groupName)

    def addParam(self, param):
        param = cleanCell(param)
        if len(param) == 0:
            return

        if 'param' not in self.init:
            self.init['param'] = {}
        if param not in self.init['param']:
            self.init['param'].append(param)

    def addMsg2MC(self, msg2mc):
        msg2mc = cleanCell(msg2mc)
        if len(msg2mc) == 0:
            return      

        if msg2mc not in self.init['msg2mc']:
            self.init['msg2mc'].append(msg2mc)

    def validate(self):
        if not validateFlag:
            return True, ""

        if self.cmpptn not in cmpPtnInstDict:
            print_err('cp name "{}" in Measure init not recognized'.format(self.cmpptn))
            exit(1)

        msgs = []
        if not validateBool(self.init['trace']):
            msg = 'Measure trace parameter "{}" needs to be a boolean'.format(self.init['trace'])
            msgs.append(msg)

        ok, msg = validateFuncInCP(self.cmpptn,  self.label, self.fnclass, "measure init validation")
        if not ok:
            msgs.append(msg)

        if len(msgs) > 0:
            return False, '\n'.join(msgs)

        return True, ""

    def serializeDict(self):
        self.init['trace'] = cnvrtBool(self.init['trace'])
        return self.init


class Start:
    def __init__(self, row):
        self.fnclass = 'start'
        self.cmpptn = rtnCell(row, startIdx, startReq, 'cmpptn')
        self.label = rtnCell(row, startIdx, startReq, 'label')
        pcktlen = rtnCell(row, startIdx, startReq, 'pckt_len')
        msglen = rtnCell(row, startIdx, startReq, 'msg_len')
        msg_type = rtnCell(row, startIdx, startReq, 'msg_type')
        srt_time = rtnCell(row, startIdx, startReq, 'srt_time')
        data = rtnCell(row, startIdx, startReq, 'data')
        trace = rtnCell(row, startIdx, startReq, 'trace')

        self.init = {'pcktlen': pcktlen, 'msglen': msglen, 'msgtype': msg_type, 'starttime': srt_time,
            'data': data, 'groups':[], 'trace': trace, 'param': []}

    def addGroup(self, groupName):
        groupName = cleanCell(groupName)
        if len(groupName)==0:
            return
        if 'groups' not in self.init:
            self.init['groups'] = []
        if groupName not in self.init['groups']:
            self.init['groups'].append(groupName)

    def addParam(self, param):
        param = cleanCell(param)
        if len(param) == 0:
            return

        if 'param' not in self.init:
            self.init['param'] = {}
        if param not in self.init['param']:
            self.init['param'].append(param)

    def validate(self):
        if not validateFlag:
            return True, ""

        msgs = [] 
        if not validateBool(self.init['trace']):
            msg = 'Start initialization trace parameter "{}" needs to be boolean'.format(self.init['trace'])
            msgs.append(msg)           
   
        if self.cmpptn not in cmpPtnInstDict:
            msg = 'cp name "{}" in Start init not recognized'.format(self.cmpptn)
            msgs.append(msg) 
        else: 
            ok, msg = validateFuncInCP(self.cmpptn, self.label, self.fnclass, "start init validation")
            if not ok:
                msgs.append(msg)

        # check lengths of pckt and msg
        if (not (0 <= int(self.init['pcktlen']) < 1560) or \
                not (0 <= int(self.init['msglen']) < 1560) or \
                not (int(self.init['pcktlen']) <= int(self.init['msglen']))) :

            msg = 'initial pckt or msg length size problem'
            msgs.append(msg)

        try:
            starttime = float(self.init['starttime'])
        except:
            msg = 'start function gives non floating point start time {}'.format(self.init['starttime'])
            msgs.append(msg)

        if len(msgs) > 0:
            return False, '\n'.join(msgs)

        return True, ""

    def serializeDict(self):
        self.init['trace'] = cnvrtBool(self.init['trace'])

        if isinstance(self.init['starttime'], str) and self.init['starttime'].find('$') == -1:
            self.init['starttime'] = float(self.init['starttime'])
        if isinstance(self.init['pcktlen'], str) and self.init['pcktlen'].find('$') == -1:
            self.init['pcktlen'] = int(self.init['pcktlen'])
        if isinstance(self.init['msglen'], str) and self.init['msglen'].find('$') == -1:
            self.init['msglen'] = int(self.init['msglen'])

        if 'data' in self.init:
            if self.init['data'].startswith('float('):
                self.init['data'] = self.init['data'].replace('float(','str(')
            elif self.init['data'].startswith('int('):
                self.init['data'] = self.init['data'].replace('int(','str(')
            else:
                self.init['data'] = self.init['data'].replace('"','')
                self.init['data'] = str(self.init['data'])

        self.init['data'] = str(self.init['data'])
        return self.init

class Feed:
    def __init__(self, row):
        self.fnclass = 'feed'
        self.cmpptn = rtnCell(row, feedIdx, feedReq, 'cmpptn')
        self.label = rtnCell(row, feedIdx, feedReq, 'label')
        self.srcip = rtnCell(row, feedIdx, feedReq, 'src_ip')
        self.dstip = rtnCell(row, feedIdx, feedReq, 'dst_ip')
      
        msg_type = rtnCell(row, feedIdx, feedReq, 'msg_type')
        data  = rtnCell(row, feedIdx, feedReq, 'data')
        trace = rtnCell(row, feedIdx, feedReq, 'trace')
      
        self.init = {'srcip': self.srcip, 'dstip': self.dstip, 'msgtype': msg_type,
            'data': data, 'groups':[], 'trace': trace}

    def addGroup(self, groupName):
        groupName = cleanCell(groupName)
        if len(groupName)==0:
            return
        if 'groups' not in self.init:
            self.init['groups'] = []
        if groupName not in self.init['groups']:
            self.init['groups'].append(groupName)

    def addParam(self, param):
        param = cleanCell(param)
        if len(param) == 0:
            return

        if 'param' not in self.init:
            self.init['param'] = {}
        if param not in self.init['param']:
            self.init['param'].append(param)

    def validate(self):
        if not validateFlag:
            return True, ""
 
        msgs = []

        if not validateBool(self.init['trace']):
            msg = 'Start initialization trace parameter "{}" needs to be boolean'.format(self.init['trace'])
            msgs.append(msg)           
   
        if self.cmpptn not in cmpPtnInstDict:
            msg = 'cp name "{}" in Feed init not recognized'.format(self.cmpptn)
            msgs.append(msg) 
        else: 
            ok, msg = validateFuncInCP(self.cmpptn, self.label, self.fnclass, "feed init validation")
            if not ok:
                msgs.append(msg)


        # exactly one of self.srcip and self.dstip has to be specified
        
        if not (len(self.srcip) == 0)^(len(self.dstip) == 0) :
            msg = 'exactly one of feed srcip or dstip must be empty src ({}) {} dst ({}) {}'.format(self.srcip, len(self.srcip) == 0, self.dstip, len(self.dstip) == 0)
            msgs.append(msg)

        if len(self.srcip) > 0 and len(self.dstip) == 0 :
            if self.srcip.find(':') == -1 :
                msg = 'feed source description {} not in format IP:port'.format(self.srcip)
                msgs.append(msg)
            else:
                pieces = self.srcip.split(':')
                if len(pieces) != 2:
                    msg = 'feed source description {} not in format FeedName,IP:port'.format(self.srcip)
                    msgs.append(msg)
                else:
                    if pieces[0] != "*" and not is_legal_ip_address(pieces[0]):
                        msg = 'feed source description {} not in format FeedName,IP:port'.format(self.srcip)
                        msgs.append(msg)

                    if pieces[1] != '*':
                        try:
                            portNum = int(pieces[1])
                            if not portNum > 0:
                                msg = 'feed source description {} needs positive port number'.format(self.srcip)
                                msgs.append(msg)
                        except:
                            msg = 'feed source description {} needs positive port number'.format(self.srcip)
                            msgs.append(msg)

        if len(self.dstip) > 0 and len(self.srcip) == 0 :
            if self.dstip.find(':') == -1 :
                msg = 'feed destination description {} not in format IP:port'.format(self.dstip)
                msgs.append(msg)
            else:
                pieces = self.dstip.split(':')
                if len(pieces) != 2:
                    msg = 'feed destination description {} not in format FeedName,IP:port'.format(self.dstip)
                    msgs.append(msg)
                else:
                    if pieces[0] != "*" and not is_legal_ip_address(pieces[0]):
                        msg = 'feed destination description {} not in format FeedName,IP:port'.format(self.dstip)
                        msgs.append(msg)

                    if pieces[1] != '*':
                        try:
                            portNum = int(pieces[1])
                            if not portNum > 0:
                                msg = 'feed destination description {} needs positive port number'.format(self.dstip)
                                msgs.append(msg)
                        except:
                            msg = 'feed destination description {} needs positive port number'.format(self.dstip)
                            msgs.append(msg)

        if len(msgs) > 0:
            return False, '\n'.join(msgs)

        return True, ""

    def serializeDict(self):
        self.init['trace'] = cnvrtBool(self.init['trace'])

        if 'data' in self.init:
            if self.init['data'].startswith('float('):
                self.init['data'] = self.init['data'].replace('float(','str(')
            elif self.init['data'].startswith('int('):
                self.init['data'] = self.init['data'].replace('int(','str(')
            else:
                self.init['data'] = self.init['data'].replace('"','')
                self.init['data'] = str(self.init['data'])

        self.init['data'] = str(self.init['data'])
        return self.init

class Finish:
    def __init__(self, row):
        fx = finishIdx
        fr = finishReq
        self.fnclass  = 'finish'
        self.cmpptn = rtnCell(row, fx, fr, 'cmpptn')
        self.label  = rtnCell(row, fx, fr, 'label')
        trace = rtnCell(row, fx, fr, 'trace')
        data = rtnCell(row, fx, fr, 'data')

        self.init = {'trace': trace, 'msg2mc': [], 'data': data, 'groups':[], 'param':[]} 

    def addGroup(self, groupName):
        groupName = cleanCell(groupName)
        if len(groupName)==0:
            return
        if 'groups' not in self.init:
            self.init['groups'] = []
        if groupName not in self.init['groups']:
            self.init['groups'].append(groupName)

    def addParam(self, param):
        param = cleanCell(param)
        if len(param) == 0:
            return

        if 'param' not in self.init:
            self.init['param'] = {}
        if param not in self.init['param']:
            self.init['param'].append(param)

    def addMsg2MC(self, msg2mc):
        msg2mc = cleanCell(msg2mc)
        if len(msg2mc) == 0:
            return      

        if msg2mc not in self.init['msg2mc']:
            self.init['msg2mc'].append(msg2mc)

    def validate(self):
        if not validateFlag:
            return True, ""

        if self.cmpptn not in cmpPtnInstDict:
            print_err('cp name "{}" in Finish init not recognized'.format(self.cmpptn))
            exit(1)
    
        msgs = []
        ok, msg = validateFuncInCP(self.cmpptn, self.label, self.fnclass, "finish init validation")
        if not ok:
            msgs.append(msg)

        if not validateBool(self.init['trace']):
            msg = 'finish initialization trace parameter "{}" needs to be boolean'.format(self.init['trace'])
            msgs.append(msg)

        if len(msgs) > 0:
            return False, '\n'.join(msgs)

        return True, ""

    def serializeDict(self):
        self.init['trace'] = cnvrtBool(self.init['trace'])
        self.init['data'] = str(self.init['data'])
        return self.init

class ProcessPckt:
    def __init__(self, row):
        px = processPcktIdx
        pr = processPcktReq
        self.fnclass = 'processpckt'
        self.cmpptn = rtnCell(row, px, pr, 'cmpptn')
        self.label = rtnCell(row, px, pr, 'label')
        accel_name = rtnCell(row, px, pr, 'accel_name')
        trace = rtnCell(row, px, pr, 'trace')
        
        self.init = {'timing': [], 
            'accelname': accel_name, 'trace': trace, 'msg2mc': [], 'msg2msg': [], 'groups':[], 'param':[]}


    def addParam(self, param):
        param = cleanCell(param)
        if len(param) == 0:
            return

        if 'param' not in self.init:
            self.init['param'] = {}
        if param not in self.init['param']:
            self.init['param'].append(param)

    def addMsg2MC(self, msg2mc):
        msg2mc = cleanCell(msg2mc)
        if len(msg2mc) == 0:
            return
        
        if msg2mc not in self.init['msg2mc']:
            self.init['msg2mc'].append(msg2mc)
        
    def addMsg2Msg(self, msg2msg):
        msg2msg = cleanCell(msg2msg)
        if len(msg2msg) == 0:
            return
        if msg2msg not in self.init['msg2msg']:
            self.init['msg2msg'].append(msg2msg)

    def addTiming(self, timingCode):
        timingCode = cleanCell(timingCode)
        if len(timingCode) == 0:
            return
        if timingCode not in self.init['timing']:
            self.init['timing'].append(timingCode)
   
    def addGroup(self, groupName):
        groupName = cleanCell(groupName)
        if len(groupName)==0:
            return
        if 'groups' not in self.init:
            self.init['groups'] = []
        if groupName not in self.init['groups']:
            self.init['groups'].append(groupName)
 
    def validate(self):
        # remember this function if it has an interesting timing code dictionary
        if len(self.init['timing']) > 0:
            TimingCodeFuncs.append(self)

        if not validateFlag:
            return True, ""

        if self.cmpptn not in cmpPtnInstDict:
            print_err('cp name "{}" in ProcessPckt not recognized'.format(self.cmpptn))
            exit(1)

        msgs = []
        if not validateBool(self.init['trace']):
            msg = 'processPckt initialization trace parameter "{}" needs to be boolean'.format(self.init['trace'])
            msgs.append(msg)

        ok, msg = validateFuncInCP(self.cmpptn, self.label, self.fnclass, "processPckt init validation")
        if not ok:
            msgs.append(msg)

        cpi = cmpPtnInstByName[self.cmpptn]
        if cpi is None:
            msg = 'no comp pattern with name "{}" is defined'.format(self.cmpptn)
            msgs.append(msg)
        else:  
            cpfi = cpi.getFuncInst(self.label)
            if cpfi is None:
                msg = 'no function label "{}" in CP'.format(self.label, self.cmpptn)
                msgs.append(msg)

        if len(msgs) > 0:
            return False, '\n'.join(msgs)

        for timingCode in self.init['timing']:
            mc, _ = timingCode.split(',')
            # check if timing code key is the msgType on an input edge
            # to the function being initialized.
            ok, msg = cpfi.msgOnInEdge(mc)
            if not ok:
                msgs.append(msg)
      
        if len(msgs) > 0:
            return False, '\n'.join(msgs)

        return True, ""

    def repTC(self):
        rep = {} 
        rep['cmpptn'] = self.cmpptn
        rep['label'] = self.label
        rep['timing'] = []

        for entry in self.init['timing']:
            mc, tc = entry.split(',')
            if entry not in rep['timing']:
                rep['timing'].append(tc)

        self.init['cmpptn'] = self.cmpptn
        self.init['label'] = self.label
        return rep

    def serializeDict(self):
        self.init['trace'] = cnvrtBool(self.init['trace'])
        return self.init

class Transfer:
    def __init__(self, row):
        tx = transferIdx
        tr = transferReq
        self.fnclass = 'transfer'
        self.cmpptn = rtnCell(row, tx, tr, 'cmpptn')
        self.label = rtnCell(row, tx, tr, 'label')
        carried  = rtnCell(row, tx, tr, 'carried')
        xcp = rtnCell(row, tx, tr, 'xcp')
        xlabel = rtnCell(row, tx, tr, 'xlabel')
        xmsgtype = rtnCell(row, tx, tr, 'xmsg_type')
        trace = rtnCell(row, tx, tr, 'trace')

        self.init = {'carried': carried, 'xcp': xcp, 'xlabel':xlabel, 'xmsgtype': xmsgtype,
            'trace': trace, 'msg2mc': [], 'groups':[], 'param':[] }

    def addGroup(self, groupName):
        groupName = cleanCell(groupName)
        if len(groupName)==0:
            return
        if 'groups' not in self.init:
            self.init['groups'] = []
        if groupName not in self.init['groups']:
            self.init['groups'].append(groupName)
   
    def addParam(self, param):
        param = cleanCell(param)
        if len(param) == 0:
            return

        if 'param' not in self.init:
            self.init['param'] = {}
        if param not in self.init['param']:
            self.init['param'].append(param)

    def addMsg2MC(self, msg2mc):
        msg2mc = cleanCell(msg2mc)
        if len(msg2mc) == 0:
            return
        
        if msg2mc not in self.init['msg2mc']:
            self.init['msg2mc'].append(msg2mc)
        
    def validate(self):
        if not validateFlag:
            return True, ""

        if self.init['carried'] == "1":
            return True, ""

        if self.cmpptn not in cmpPtnInstDict:
            print_err('cp name "{}" in Transfer init not recognized'.format(self.cmpptn))
            exit(1)

        msgs = []
        if not validateBool(self.init['trace']):
            msg = 'transfer initialization trace parameter "{}" needs to be boolean'.format(self.init['trace'])
            msgs.append(msg)

        if not validateBool(self.init['carried']):
            msg = 'transfer initialization carried parameter "{}" needs to be boolean'.format(self.init['carried'])
            msgs.append(msg)

        ok, msg = validateFuncInCP(self.cmpptn, self.label, self.fnclass, "transfer init validation")
        if not ok:
            msgs.append(msg)

        if not cnvrtBool(self.init['carried']) == 1 and self.init['xcp'] not in cmpPtnInstDict:
            msg = 'cp name "{}" in transfer init not recognized'.format(self.init['xcp'])
            return False, msg 

        if not cnvrtBool(self.init['carried']) == 1:
            ok, msg = validateFuncInCP(self.init['xcp'], self.init['xlabel'], self.fnclass, "transfer init validation")
            if not ok:
                msgs.append(msg)

        if len(msgs) > 0:
            return False, '\n'.join(msgs)

        return True, ""

    def serializeDict(self):
        self.init['trace']   = cnvrtBool(self.init['trace'])
        self.init['carried'] = cnvrtBool(self.init['carried'])
        return self.init

class MetaData:
    def __init__(self, row):
        mx = metaIdx
        mr = metaReq
        self.fnclass = 'metadata'
        self.cmpptn = rtnCell(row, mx, mr, 'cmpptn')
        self.label = rtnCell(row, mx, mr, 'label')
        trace = rtnCell(row, mx, mr, 'trace')
        
        self.init = {'remove':[], 'add_data':[], 'trace':trace, 'groups':[], 'param': []}

    def addGroup(self, groupName):
        groupName = cleanCell(groupName)

        if len(groupName) == 0:
            return

        if 'groups' not in self.init:
            self.init['groups'] = []
        if groupName not in self.init['groups']:
            self.init['groups'].append(groupName)
        
    def validate(self):
        if not validateFlag:
            return True, ""

        if self.cmpptn not in cmpPtnInstDict:
            print_err('cp name "{}" in Transfer init not recognized'.format(self.cmpptn))
            exit(1)

        msgs = []
        if not validateBool(self.init['trace']):
            msg = 'transfer initialization trace parameter "{}" needs to be boolean'.format(self.init['trace'])
            msgs.append(msg)

        ok, msg = validateFuncInCP(self.cmpptn, self.label, self.fnclass, "metadata init validation")
        if not ok:
            msgs.append(msg)

        if len(msgs) > 0:
            return False, '\n'.join(msgs)

        return True, ""

    def serializeDict(self):
        self.init['trace']   = cnvrtBool(self.init['trace'])
        return self.init

def validateCmpPtns():
    global validateFlag

    if not validateFlag:
        return True, ""

    msgs  = []
    for cmpPtnInstName, cpi in cmpPtnInstDict.items():
        valid, msg = cpi.validate()
        if not valid:
            msgs.append(msg)
            
    if len(msgs) > 0:
        return False, '\n'.join(msgs)
    return True, ""


def validateConnections():

    if not validateFlag:
        return True, ""

    msgs = []
    for conn in connectionList:
        valid, msg = conn.validate()
        if not valid:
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
    if v in ('FALSE','False','false','F','f','0',0):
        return True, ""
    return False, "error in boolean variable"

def cnvrtBool(v):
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

# 
def validateFuncInCP(cmpPtnName, funcName, funcClass, msg):
    if not validateFlag:
        return True, ""

    if len(cmpPtnName) == 0:
        return False, "unexpected empty cmpPtn name"

    if cmpPtnName not in cmpPtnInstDict:
        msg = '{}: CP "{}" not found in declared comp patterns'.format(msg,cmpPtnName)
        return False, msg  

    cpi = cmpPtnInstDict[cmpPtnName]
    for func in cpi.funcInstList: 
        if func.funcName == funcName:
            if func.fnclassName.lower() == funcClass.lower():
                return True, ""

    msg = '{}: func "{}" of class "{}" not found in CP "{}"'.format(msg, funcName, funcClass, cmpPtnName)
    return False, msg 

def validateFunc(cmpPtnClass, funcName, ):
    if cmpPtnClass in mcodes:
        return True, ""
    return False, 'CmpPtn class "{}" not recognized'.format(cmpPtnClass)


def validateCP(cmpPtnName, msg):
    if not validateFlag:
        return True, ""

    if len(cmpPtnName) == 0:
        return False, "unexpected empty cmpPtn name"

    if cmpPtnName not in cmpPtnInstDict:
        msg = '{}: CP "{}" not found in declared comp patterns'.format(msg,cmpPtnName)
        return False, msg  

    return True, ""

def validateMCInClass(mc, funcClass, msg):
    if not validateFlag:
        return True, ""

    if len(mc) == 0:
        return False, "expected non-empty method code in connection statement"

    if funcClass not in mcodes:
        msg = 'declared function class "{}" not associated with pces'.format(funcClass)
        return False, msg
   
    if mc not in mcodes[funcClass]:
        msg = 'method code "{}" not in pces list of methods for function class "{}"'.format(mc, funcClass)
        return False, msg 

    return True, ""

def cfgStr(initDict):
    cfg = json.dumps(initDict) 
    return cfg

def validateInitializations(initClassDict):
    if not validateFlag:
        return True, ""

    errors = 0

    # go through the cmpPtns and their functions and make sure each is represented
    # in initClassDict
    msgs = []
    for cmpPtnName, cmpPtnInst in cmpPtnInstDict.items():
        if cmpPtnName not in initClassDict:
            msgs.append('comp pattern "{}" has no initializations for its functions'.format(cmpPtnName))
            continue
   
        for func in cmpPtnInst.funcInstList:
            if func.funcName not in initClassDict[cmpPtnName]:
                msgs.append('comp pattern "{}" function "{}" has no initializations for its functions'.format(cmpPtnName, func.funcName))
                continue


    # now validate the initializations we do have
    for cpName, funcInitDict in initClassDict.items():
        for funcName, funcClass in funcInitDict.items():
            # make sure that function has an init line
            valid, msg = funcClass.validate()
            if not valid:
                msgs.append(msg)

    if len(msgs) > 0:
        return False, '\n'.join(msgs)

    return True,""

def directoryAccessible(path):
    try:
        os.access(path, os.R_OK)
    except OSError:
        return False
    else:
        return True

def cleanRow(row):
    rtn = []
    poundSeen = False
    for r in row:
        if r.startswith('#!') or poundSeen:
            r = ''             
        elif len(rtn) > 0 and r.startswith('#'):
            poundSeen = True
            r = '' 
        rtn.append(r)

    return rtn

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

def addInitClass(cmpPtnName, funcLabel, func):
    if len(cmpPtnName.strip()) == 0 or len(funcLabel.strip()) == 0:
        return

    if cmpPtnName not in initClassDict:
        initClassDict[cmpPtnName] = {}
    initClassDict[cmpPtnName][funcLabel] = func

def assignListItem(value, tgtList):
    if len(value) > 0:
        tgtList.append(value)    

def is_legal_ip_address(ip_string):
  """
  Tests if a string represents a legal IPv4 or IPv6 address.

  Args:
    ip_string: The string to be tested.

  Returns:
    True if the string is a legal IP address, False otherwise.
  """
  try:
    ipaddress.ip_address(ip_string)
    return True
  except ValueError:
    return False


def main():
    global mcodes, validateFlag, initClassDict

    parser = argparse.ArgumentParser()
    parser.add_argument(u'-name', metavar = u'name of system', dest=u'name', required=True)
    parser.add_argument(u'-validate', action='store_true', required=False)

    parser.add_argument(u'-csvDir', metavar = u'directory where csv file is found', dest=u'csvDir', required=True)
    parser.add_argument(u'-yamlDir', metavar = u'directory where yaml are stored', dest=u'yamlDir', required=True)
    parser.add_argument(u'-descDir', metavar = u'directory where auxilary descriptions are stored', 
            dest=u'descDir', required=True)

    # csv input file
    parser.add_argument(u'-csvIn', metavar = u'input csv file name', dest=u'csv_input', required=True)

    # output in the format of cp.yaml
    parser.add_argument(u'-cmpptn', metavar = u'cp file name', dest=u'cmpptn_output', required=True)

    # output in the format of cpInit.yaml
    parser.add_argument(u'-cpInit', metavar = u'cpInit file name', dest=u'cpInit_output', required=True)

    parser.add_argument(u'-cpuOpsDescIn', metavar = u'input operations in the function table for a given cpu Model', 
        dest=u'cpuOpsDesc_input', required=True)

    # method code file is json dictionary whose key is the known function classes
    # and the value is a list of method codes recognized by that class
    parser.add_argument(u'-mc', metavar = u'input method code map file name', dest=u'mc_input', required=True)

    # output of a dictionary whose keys are the comp pattern names, and the value of each
    # is a list of function labels bound to that comp pattern
    parser.add_argument(u'-funcsDescOut', metavar = u'output description of cmpptns and labels', dest=u'funcsDesc_output', required=True)
  
    # output of a list of dictionaries, each identifying a function (by cmp ptn and label) and its timing table.
    # when we do the mapping build we can validate that timing table dictionary
    parser.add_argument(u'-tcDescOut', metavar = u'file name to write description of comp pattern functions that have timing tables',
        dest=u'tcDesc_output', required=True) 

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

    csvDir = args.csvDir
    yamlDir = args.yamlDir
    descDir = args.descDir

    validateFlag = args.validate

    # make sure we have access to these directories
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
    #mc_input_file = os.path.join(descDir, args.mc_input)
    exprmnt_input_file = os.path.join(descDir, 'exprmnt.json')
    cpuOpsDesc_input_file = os.path.join(descDir, args.cpuOpsDesc_input)

    cmpptn_output_file = os.path.join(yamlDir, args.cmpptn_output)
    cpInit_output_file = os.path.join(yamlDir, args.cpInit_output)

    funcsDesc_output_file = os.path.join(descDir, args.funcsDesc_output)
    tcDesc_output_file = os.path.join(descDir, args.tcDesc_output)

    sysname = args.name

    errs = 0
    input_files = (csv_input_file, cpuOpsDesc_input_file, exprmnt_input_file)
    for input_file in input_files:
        if not os.path.isfile(input_file):
            print_err('unable to open input file "{}"'.format(input_file))
            errs += 1
 
    if errs > 0:
        exit(0)

    connections = False
    patterns = False
    initializations = False

    with open(cpuOpsDesc_input_file,'r') as rf:
        cpuOps = json.load(rf)

    with open(exprmnt_input_file, 'r') as rf:
        exprmnts = json.load(rf)

    # gather up the unique operation names
    for _, opList in cpuOps.items():
        for op in opList:
            if not op in allOps:
                allOps.append(op)

    msgs = []
    with open(csv_input_file, newline='') as rf:
        csvrdr = csv.reader(rf)
        lineNum = 0
        transition = False
        for raw in csvrdr:
            row = []
            for v in raw:
                row.append(v.strip())

            row = row[:width]

            row = cleanRow(row)

            if row[0].find('#') > -1:
                continue

            if empty(row):
                continue
            
            if unnamed(row):
                continue

            lineNum += 1

            if row[0].find("Patterns") > -1:
                patterns = True
                maxCol = len(ptnKeys) 
                cmpPtnLabel = ''
                cmpPtnName = ''
                cmpPtnType = ''
                funcClass = ''
                funcLabel = ''
                srvOp = ''
                srvFunc = ''
                transition = True
                continue
            
            if row[0].find("Connections") > -1:
                # validate these now so that when reading connections we're assured of
                # binding between cmpPtn and labels
                valid, msg = validateCmpPtns()
                if not valid:
                    print_err(msg)
                    exit(1)
                maxCol = len(connKeys)

                # validate the cmpPtns
                patterns = False
                connections = True
                transition = True
                srcCP = ''
                dstCP = ''
                srcLabel = ''
                dstLabel = ''
                msgType = ''
                continue

            if row[0].find("Initializations") > -1:
                initializations = True
                maxCol = width+1
                patterns = False
                connections = False
                className = ''
                transition = True
                continue

            if patterns:
                if transition and len(row[0]) == 0:
                    continue

                if transition:
                    findIdxes(row, ptnKeys, ptnIdx, ptnReq, False)
                    maxCol = len(ptnKeys)
                    transition = False
                    continue

                row = row[:maxCol+1]

                cmpptn = rtnCell(row, ptnIdx, ptnReq, 'cmpptn')

                if len(cmpptn) > 0:
                    patternInit = Pattern(row)

                func_label_class = rtnCell(row, ptnIdx, ptnReq, 'func_label_class')
                if len(func_label_class) > 0:
                    patternInit.addFunc(func_label_class)

                srv_label_op = rtnCell(row, ptnIdx, ptnReq, 'srv_label_op')
                if len(srv_label_op) > 0:
                    patternInit.addService(srv_label_op)

                continue
    
            if connections:
                if transition and len(row[0]) == 0:
                    continue

                if transition:
                    findIdxes(row, connKeys, connIdx, connReq, False)
                    maxCol = len(connKeys)
                    transition = False
                    continue

                row = row[:maxCol+1]

                connectionList.append(Connection(row))
                continue

            if initializations:
                if len(row[0]) > 0 and className != row[0]:
                    # new class. N.B. we otherwise 'coast' maintaining the previous one
                    pieces = row[0].split()
                    if pieces[1].lower() == 'class':
                        className = pieces[0].strip()
                        if className in classDict:
                            findIdxes(row, classDict[className]['keys'], classDict[className]['idx'], classDict[className]['req'], True) 

                        maxCol = len(classDict[className]['keys'])+2

                        #cmpPtnName = row[classDict[className]['idx']['cmpptn']].strip()
                        #funcLabel  = row[classDict[className]['idx']['label']].strip()
                        prev_cmpPtnName = 'empty'
                        prev_funcLabel = 'empty'

                        startClass = True

                        continue

                row = row[:maxCol+1]

                if className == 'srvReq':
                        cmpPtnName = rtnCell(row, srvReqIdx, srvReqReq, 'cmpptn')  
                        funcLabel  = rtnCell(row, srvReqIdx, srvReqReq, 'label')  
                
                        startClass = (prev_cmpPtnName != cmpPtnName or prev_funcLabel != funcLabel)
                        if startClass:
                            # first time creates the class
                            srvReqInit = SrvReq(row)
                            addInitClass(cmpPtnName, funcLabel, srvReqInit)

                        prev_cmpPtnName = cmpPtnName
                        prev_funcLabel = funcLabel

                        msg2mc = rtnCell(row, srvReqIdx, srvReqReq, 'msg2mc')
                        assignListItem(msg2mc, srvReqInit.init['msg2mc'])

                        msg2msg = rtnCell(row, srvReqIdx, srvReqReq, 'msg2msg')
                        assignListItem(msg2msg, srvReqInit.init['msg2msg'])

                        param = rtnCell(row, srvReqIdx, srvReqReq, 'param')
                        assignListItem(param, srvReqInit.init['param'])

                        group = rtnCell(row, srvReqIdx, srvReqReq, 'groups')
                        assignListItem(group, srvReqInit.init['groups'])

                elif className == 'srvRsp': 
                        # srvRsp carries a map so we treat its initialization differently
                        cmpPtnName = rtnCell(row, srvRspIdx, srvRspReq, 'cmpptn')  
                        funcLabel  = rtnCell(row, srvRspIdx, srvRspReq, 'label')  
                        startClass = (prev_cmpPtnName != cmpPtnName or prev_funcLabel != funcLabel)
                        if startClass:
                            # first time creates the class
                            srvRspInit = SrvRsp(row)
                            addInitClass(cmpPtnName, funcLabel, srvRspInit)

                        prev_cmpPtnName = cmpPtnName
                        prev_funcLabel = funcLabel

                        msg2mc = rtnCell(row, srvRspIdx, srvRspReq, 'msg2mc')
                        assignListItem(msg2mc, srvRspInit.init['msg2mc'])

                        msg2msg = rtnCell(row, srvRspIdx, srvRspReq, 'msg2msg')
                        assignListItem(msg2msg, srvRspInit.init['msg2msg'])

                        param = rtnCell(row, srvRspIdx, srvRspReq, 'param')
                        assignListItem(param, srvRspInit.init['param'])
        
                        group = rtnCell(row, srvRspIdx, srvRspReq, 'groups')
                        assignListItem(group, srvRspInit.init['groups'])

                        timing = rtnCell(row, srvRspIdx, srvRspReq, 'timing')
                        assignListItem(timing, srvRspInit.init['timing'])

                        directprefix = rtnCell(row, srvRspIdx, srvRspReq, 'directprefix')
                        assignListItem(directprefix, srvRspInit.init['directprefix'])   

                elif className == 'processPckt': 
                        cmpPtnName = rtnCell(row, processPcktIdx, processPcktReq, 'cmpptn')  
                        funcLabel  = rtnCell(row, processPcktIdx, processPcktReq, 'label')  
                        startClass = (prev_cmpPtnName != cmpPtnName or prev_funcLabel != funcLabel)
                        if startClass:
                            processPcktInit = ProcessPckt(row)
                            addInitClass(cmpPtnName, funcLabel, processPcktInit)

                        prev_cmpPtnName = cmpPtnName
                        prev_funcLabel = funcLabel

                        msg2mc = rtnCell(row, processPcktIdx, processPcktReq, 'msg2mc')
                        assignListItem(msg2mc, processPcktInit.init['msg2mc'])

                        msg2msg = rtnCell(row, processPcktIdx, processPcktReq, 'msg2msg')
                        assignListItem(msg2msg, processPcktInit.init['msg2msg'])

                        param = rtnCell(row, processPcktIdx, processPcktReq, 'param')
                        assignListItem(param, processPcktInit.init['param'])

                        group = rtnCell(row, processPcktIdx, processPcktReq, 'groups')
                        assignListItem(group, processPcktInit.init['groups'])

                        timing = rtnCell(row, processPcktIdx, processPcktReq, 'timing')
                        assignListItem(timing, processPcktInit.init['timing'])
                                                                                                                                                   
                elif className == 'transfer': 
                        cmpPtnName = rtnCell(row, transferIdx, transferReq, 'cmpptn')  
                        funcLabel  = rtnCell(row, transferPcktIdx, transferReq, 'label')  
                        startClass = (prev_cmpPtnName != cmpPtnName or prev_funcLabel != funcLabel)
                        if startClass:
                            transferInit = Transfer(row)
                            addInitClass(cmpPtnName, funcLabel, transferInit)

                        prev_cmpPtnName = cmpPtnName
                        prev_funcLabel = funcLabel

                        msg2mc = rtnCell(row, transferIdx, transferReq, 'msg2mc')
                        assignListItem(msg2mc, transferInit.init['msg2mc'])

                        msg2msg = rtnCell(row, transferIdx, transferReq, 'msg2msg')
                        assignListItem(msg2msg, transferInit.init['msg2msg'])

                        param = rtnCell(row, transferIdx, transferReq, 'param')
                        assignListItem(param, transferInit.init['param'])

                        group = rtnCell(row, transferIdx, transferReq, 'groups')
                        assignListItem(group, transferInit.init['groups'])

                        timing = rtnCell(row, transferIdx, transferReq, 'timing')
                        assignListItem(timing, transferInit.init['timing'])
                                                                                                                                                   
                elif className == 'measure': 
                        cmpPtnName = rtnCell(row, measureIdx, measureReq, 'cmpptn')  
                        funcLabel  = rtnCell(row, measureIdx, measureReq, 'label')  
                        startClass = (prev_cmpPtnName != cmpPtnName or prev_funcLabel != funcLabel)
                        if startClass:
                            measureInit = Measure(row)
                            addInitClass(cmpPtnName, funcLabel, measureInit)

                        prev_cmpPtnName = cmpPtnName
                        prev_funcLabel = funcLabel

                        msg2mc = rtnCell(row, measureIdx, measureReq, 'msg2mc')
                        assignListItem(msg2mc, measureInit.init['msg2mc'])

                        param = rtnCell(row, measureIdx, measureReq, 'param')
                        assignListItem(param, measureInit.init['param'])

                        group = rtnCell(row, measureIdx, measureReq, 'groups')
                        assignListItem(group, measureInit.init['groups'])


                elif className == 'start': 
                        cmpPtnName = rtnCell(row, startIdx, startReq, 'cmpptn')  
                        funcLabel  = rtnCell(row, startIdx, startReq, 'label')  
                        startClass = (prev_cmpPtnName != cmpPtnName or prev_funcLabel != funcLabel)
                        if startClass: 
                            startInit = Start(row) 
                            addInitClass(cmpPtnName, funcLabel, startInit)

                        prev_cmpPtnName = cmpPtnName
                        prev_funcLabel = funcLabel


                        param = rtnCell(row, startIdx, startReq, 'param')
                        assignListItem(param, startInit.init['param'])

                        group = rtnCell(row, startIdx, startReq, 'groups')
                        assignListItem(group, startInit.init['groups'])

                elif className == 'feed': 
                        cmpPtnName = rtnCell(row, feedIdx, feedReq, 'cmpptn')  
                        funcLabel  = rtnCell(row, feedIdx, feedReq, 'label')  
                        startClass = (prev_cmpPtnName != cmpPtnName or prev_funcLabel != funcLabel)
                        if startClass:
                            feedInit = Feed(row)
                            addInitClass(cmpPtnName, funcLabel, feedInit)

                        prev_cmpPtnName = cmpPtnName
                        prev_funcLabel = funcLabel

                        param = rtnCell(row, feedIdx, feedReq, 'param')
                        assignListItem(param, feedInit.init['param'])

                        group = rtnCell(row, feedIdx, feedReq, 'groups')
                        assignListItem(group, feedInit.init['groups'])

                elif className == 'finish': 
                        cmpPtnName = rtnCell(row, finishIdx, finishReq, 'cmpptn')  
                        funcLabel  = rtnCell(row, finishIdx, finishReq, 'label')  
                        startClass = (prev_cmpPtnName != cmpPtnName or prev_funcLabel != funcLabel)
                        if startClass:
                            finishInit = Finish(row)
                            addInitClass(cmpPtnName, funcLabel, finishInit)

                        prev_cmpPtnName = cmpPtnName
                        prev_funcLabel = funcLabel

                        param = rtnCell(row, finishIdx, finishReq, 'param')
                        assignListItem(param, finishInit.init['param'])

                        group = rtnCell(row, finishIdx, finishReq, 'groups')
                        assignListItem(group, finishInit.init['groups'])

                elif className == 'metadata':
                    cmpPtnName = rtnCell(row, metaIdx, metaReq, 'cmpptn')  
                    funcLabel  = rtnCell(row, metaIdx, metaReq, 'label')  
                    startClass = (prev_cmpPtnName != cmpPtnName or prev_funcLabel != funcLabel)
                    if startClass:
                        metaInit = MetaData(row)
                        addInitClass(cmpPtnName, funcLabel, metaInit)

                    prev_cmpPtnName = cmpPtnName
                    prev_funcLabel = funcLabel

                    group = rtnCell(row, metaIdx, metaReq, 'groups')
                    assignListItem(group, metaInit.init['groups'])

                    add_data  = rtnCell(row, metaIdx, metaReq, 'add_data')
                    assignListItem(add_data, metaInit.init['add_data'])

                    remove  = rtnCell(row, metaIdx, metaReq, 'remove')
                    assignListItem(remove, metaInit.init['add_data'])

                    param = rtnCell(row, metaIdx, metaReq, 'param')
                    assignListItem(param, metaInit.init['param'])

                continue

    valid, msg = validateConnections()
    if not valid:
        print_err(msg)
        exit(1)

    # validate initialization data
    valid, msg = validateInitializations(initClassDict)
    if not valid:
        msgs = msg.split('\n')
        for msg in msgs:
            print_err(msg)
        exit(1)

    valid, msg = validateCmpPtns()
    if not valid:
        msgs = msg.split('\n')
        for msg in msgs:
            print_err(msg)
        exit(1)

    patternsDict = {}
    for cmpPtnInstName, cmpPtnInst in cmpPtnInstDict.items():
        patternsDict[cmpPtnInstName] = cmpPtnInst.repDict()
 
    rtn = {'patterns': patternsDict}
    with open(cmpptn_output_file, 'w') as wf:
        yaml.dump(rtn, wf)

    # create cpInit
    cpInitDict = {'dictname': sysname, 'initlist': {}}

    # initClassDict[ cmp ptn name ][func label in cmp ptn] is the init 
    # for the class associated with that func
    for cpName, funcInitDict in initClassDict.items():

        # cpInitDict[ cpName ] is an initDict
        #FINDME need to distinguish between name and type
        initDict = {'name': cpName, 'cptype': cpName, 'useyaml': True, 'cfg': {}, 'msgs':[]}

        if cpName in messages:
            for msgType in messages[cpName]:
                msgDict = {'msgtype': msgType, 'ispckt': True}
                initDict['msgs'].append(msgDict)

        # for each function in funcInitDict create an initialization string
        for instFunc in funcInitDict:
            initDict['cfg'][instFunc] = cfgStr(funcInitDict[instFunc].serializeDict())
        cpInitDict['initlist'][cpName] = initDict  


    with open(cpInit_output_file, 'w') as wf:
        yaml.dump(cpInitDict, wf, default_flow_style=False)

    funcsDict = {}
    funcTimingCodesList = []
    for cmpptn, cmpptnInst in cmpPtnInstByName.items():
        funcsDict[cmpptn] = cmpptnInst.repFuncs()
         
    with open(funcsDesc_output_file, 'w') as wf:
        json.dump(funcsDict, wf)

    timingCodeList = []
    for funcInst in TimingCodeFuncs:
        timingCodeList.append( funcInst.repTC())

    timingCodeDict = {'Timings': timingCodeList}
    with open(tcDesc_output_file, 'w') as wf:
        json.dump(timingCodeDict, wf)

if __name__ == '__main__':
    main()

