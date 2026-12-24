def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--mode',required=True,choices=['start','smoke','recover','collect','status'])
    parser.add_argument('--max-workers',type=int)
    args=parser.parse_args()
    group=config['package_version']
    if args.mode=='status':
        status(group)
        return 0
    with exclusive(ROOT/'work'/group):
        error=''
        try:
            env=env_check.collect_env_info()
            if not env["sha256_check"]["ok"]:raise ValueError(str(env["sha256_check"]))
            if args.mode!='collect':
                if not re.fullmatch(r"[a-zA-Z0-9_./:\\-]+",ROOT.as_posix()) or len(ROOT.as_posix())>64:
                    raise ValueError('Use short ASCII path without spaces e.g. D:/sim/'+group)
                for tool in ('xvlog','xelab','xsim'):
                    if not env["tools"][tool] or not Path(env["tools"][tool]).is_file():
                        raise ValueError('Set VIVADO_BIN, missing '+tool)
                k=min(2,resolve_max_workers(config,args.max_workers)['effective_max_workers'])
                print(group,'task IDs',[t['id'] for t in tasks],'workers',k,'mode',args.mode)
                if run_stage(group,tasks,'smoke',args.mode,env,k):
                    if args.mode!='smoke':
                        run_stage(group,tasks,'formal',args.mode,env,k)
                else:
                    error='Smoke test failed or incomplete. Full run blocked.'
        except (Exception,KeyboardInterrupt) as exc:
            error=repr(exc)
            print('STOP:',error)
        outcome=collector.collect(group,tasks,error)
        if args.mode in ('start','recover'):return 0 if outcome=='FULL_DONE' else 3
        return 0 if outcome in ('FULL_DONE','SMOKE_ONLY') else 3
if __name__=='__main__':
    sys.exit(main())
