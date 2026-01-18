import sys
import os
import csv
import pdb
import yaml
import json
import argparse
import ipaddress

routeIdx = {}
routeKeys = ('name', 'desc', 'src', 'dst', 'hops')
routeReq  = ('desc', 'src', 'dst')

attrbDesc = {}
devNames = []
netNames = []
endptNames = []

routesList = []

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

def rtnCell(row, idx, req, key):
    firstCell = "".join(row[0].split())
    checkFirst = len(firstCell)>0
    if key in idx:
        pieces = row[idx[key]].split(',')
        for idx in range(0, len(pieces)):
            pieces[idx] = pieces[idx].strip()
            pieces[idx] = pieces[idx].replace(" ","_")

        value = ','.join(pieces) 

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



class Route:
    def __init__(self, row):
        self.name = rtnCell(row, routeIdx, routeReq, 'name') 
        self.desc = rtnCell(row, routeIdx, routeReq, 'desc').lower()
        self.src = rtnCell(row, routeIdx, routeReq, 'src')
        self.dst = rtnCell(row, routeIdx, routeReq, 'dst')

        self.steps = []
        idx = routeIdx['hops']
        while idx < len(row) and len(row[idx]) > 0:
            step = row[idx].strip()
            step = step.replace(" ","_")
            self.steps.append(step)
            idx += 1

    def repDict(self):
        rep = {}
        rep['name'] = self.name
        rep['desc'] = self.desc
        rep['src']  = self.src
        rep['dst']  = self.dst
        rep['steps'] = ",".join(self.steps)
        return rep

    def validate(self):
        msgs = []

        desc = self.desc
        if desc not in ('device','network'):
            msgs.append(f"route hop descriptor {self.desc} not recognized")

        srcStr = self.src
        if not (srcStr in endptNames or is_legal_ip(srcStr)):
            msgs.append(f"source identifier {srcStr} not recognized")

        dstStr = self.dst
        if not (dstStr in endptNames or is_legal_ip(dstStr)):
            msgs.append(f"destination identifier {dstStr} not recognized")

        # ensure that every step is known 
        if self.desc == 'device':
            for idx, step in enumerate(self.steps):
                if idx==0 and step not in endptNames:
                    msgs.append(f"first route device step {step} should be a recognized endpoint")
                elif 0 < idx < len(self.steps)-1 and step not in devNames:
                    msgs.append(f"route device step {step} not recognized")
                elif idx == len(self.steps)-1 and step not in endptNames:
                    msgs.append(f"last route device step {step} should be a recognized endpoint")

        elif self.desc == 'network':
            for step in self.steps:
                if step not in netNames:
                    msgs.append(f"route network step {step} not recognized")
       
        if len(msgs):
            return False, '\n'.join(msgs)
        return True, ""

def comment(row):
    for cell in row:
        if cell.strip().startswith('#'):
            return True

    return False     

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

def print_err(*a):
    print(*a, file=sys.stderr)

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
    global variableName, netNames, devNames, endptNames

    parser = argparse.ArgumentParser()
    parser.add_argument(u'-name', metavar = u'name of system', dest=u'name', required=True)
    parser.add_argument(u'-validate', action='store_true', required=False)
    parser.add_argument(u'-csvDir', metavar = u'directory where csv file is found', dest=u'csvDir', required=True)
    parser.add_argument(u'-yamlDir', metavar = u'directory where results are stored', dest=u'yamlDir', required=True)
    parser.add_argument(u'-descDir', metavar = u'directory where auxilary descriptions are stored', 
            dest=u'descDir', required=True)
    parser.add_argument(u'-attrbDescIn', metavar = u'input json file of attributes to use in validation', 
        dest=u'attrbDesc_input', required=True)
                
    # csv input file
    parser.add_argument(u'-csvIn', metavar = u'input csv file name', dest=u'csv_input', required=True)
    parser.add_argument(u'-routes', metavar = u'output file with list of routes', 
            dest=u'routes', required=True)

    cmdline = sys.argv[1:]
    if len(sys.argv) == 3 and sys.argv[1] == "-is":
        cmdline = []
        with open(sys.argv[2],"r") as rf:
            for line in rf:
                line = line.strip()
                if len(line) == 0 or line.startswith('#'):
                    continue
                cmdline.extend(line.split()) 

    with open('/tmp/cmdline','w') as wf:
        cmdstr = ' '.join(cmdline)+'\n'
        wf.write(cmdstr)
 
    args = parser.parse_args(cmdline)

    csvDir = args.csvDir
    yamlDir = args.yamlDir
    descDir = args.descDir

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
        exit(0)

    csv_input_file = os.path.join(csvDir, args.csv_input)

    routes = args.routes
    base, ext = os.path.splitext(routes)
    routesFile = base+'.yaml'
         
    routes_output_file = os.path.join(yamlDir, routesFile)

    attrbDescIn_file = os.path.join(descDir, args.attrbDesc_input)
    with open(attrbDescIn_file, 'r') as rf:
        attrbDesc = json.load(rf)

    for netDict in attrbDesc['Network']:
        netNames.append(netDict['name'])
    for rtrDict in attrbDesc['Router']:
        devNames.append(rtrDict['name'])
    for swtchDict in attrbDesc['Switch']:
        devNames.append(rtrDict['name'])
    for endptDict in attrbDesc['Endpoint']:
        endptNames.append(endptDict['name'])

    sysname = args.name

    if not os.path.isfile(csv_input_file):
        print("unable to open csv input file", csv_input_file)
        exit(0)

    routesSeen = False
    transition = False
    
    with open(csv_input_file, newline='') as rf:
        csvrdr = csv.reader(rf)
        for raw in csvrdr:
            row = []
            for v in raw:
                row.append(v.strip())

            if empty(row):
                continue

            if unnamed(row):
                continue

            if row[0] == 'Routes':
                routesSeen = True
                transition = True
                continue 

            if comment(row[0]):
                continue

            if transition:
                findIdxes(row, routeKeys, routeIdx, routeReq, False)
                transition = False
                continue

            if routesSeen:
                routesList.append(Route(row))

        msgs = []
        for route in routesList:
            valid, msg = route.validate()
            if not valid:
                msgs.append(msg)
       
        if len(msgs) > 0:
            for msg in msgs:
                print(msg)
            exit(0)

        routeList = []
        for route in routesList:
            routeList.append(route.repDict())

    routeDict = {'routes': routeList}

    with open(routes_output_file, 'w') as wf:
        #yaml.dump(routeList, wf, default_flow_style=False)
        yaml.dump(routeDict, wf)

def is_legal_ip(ip_string):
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


if __name__ == "__main__":
	main()

