

###Please setup local folder environment

#%let xptdir=/c/desktop/adam;
#%let sasdir=/c/desktop/adam;


options mautosource dlcreatedir;
libname adam "&sasdir";
options nodlcreatedir;

filename indir "&xptdir";
filename imports temp;

data _null_;
    length entry $256 fullpath $2048 quotedpath $4096;
    file imports lrecl=8192;

    if libref('adam') ne 0 then do;
        putlog "ERROR: Output library ADAM could not be assigned.";
        stop;
    end;

    did = dopen('indir');

    if did = 0 then do;
        putlog "ERROR: Cannot open input directory: &xptdir";
        stop;
    end;

    count = 0;

    do i = 1 to dnum(did);
        entry = dread(did, i);

        if lowcase(scan(entry, -1, '.')) = 'xpt' then do;
            fullpath = catx('/', symget('xptdir'), entry);
            quotedpath = quote(trim(fullpath), "'");

            put '%xpt2loc(libref=adam, filespec=' quotedpath ');';

            count + 1;
            putlog "NOTE: Queued XPT file: " entry;
        end;
    end;

    rc = dclose(did);

    putlog "NOTE: Number of XPT files queued: " count;

    if count = 0 then
        putlog "WARNING: No XPT files found in the input directory.";
run;


%include imports / source2;


proc contents data=adam._all_ nods;
run;

filename indir clear;
filename imports clear;
