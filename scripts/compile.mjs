import { execFile } from 'node:child_process';
import { mkdir, readdir, writeFile } from 'node:fs/promises';
import { availableParallelism } from 'node:os';
import { basename, delimiter, isAbsolute, join } from 'node:path';
import { promisify } from 'node:util';

const runExecutable = promisify(execFile);

export async function compile(work) {
  if (process.platform !== 'win32') throw new Error('The Civ4 engine requires the Windows VC7.1 toolchain.');
  if (typeof work !== 'string' || !isAbsolute(work)) throw new Error('The engine build directory must be an absolute path.');

  const toolkit = join('tools', 'Microsoft Visual C++ Toolkit 2003 SP1');
  const windowsSdk = join('tools', 'Microsoft SDKs', 'Windows', '6.0');
  const compiler = join(work, toolkit, 'bin', 'cl.exe');
  const linker = join(work, toolkit, 'bin', 'link.exe');
  const toolOverrides = new Set(['CL', '_CL_', 'LINK', '_LINK_', 'INCLUDE', 'LIB', 'LIBPATH', 'PATH']);
  const env = {
    ...Object.fromEntries(Object.entries(process.env).filter(([name]) => !toolOverrides.has(name.toUpperCase()))),
    INCLUDE: [join(toolkit, 'include'), join(windowsSdk, 'Include')].join(delimiter),
    LIB: [join(toolkit, 'lib'), join(windowsSdk, 'Lib')].join(delimiter),
    PATH: [join(toolkit, 'bin'), process.env.PATH].filter(Boolean).join(delimiter),
  };

  const sources = (await readdir(join(work, 'sdk'), { withFileTypes: true }))
    .filter((entry) => entry.isFile() && /\.cpp$/i.test(entry.name))
    .map((entry) => entry.name)
    .filter((name) => !['_precompile.cpp', 'cvtextscreens.cpp'].includes(name.toLowerCase()))
    .sort((a, b) => a.localeCompare(b, 'en'));
  if (!sources.length) throw new Error('The SDK directory has no C++ source files.');
  if (sources.some((name) => /[^\x20-\x7e]/.test(name))) {
    throw new Error('The VC7.1 linker requires ASCII SDK source filenames.');
  }
  await mkdir(join(work, 'out', 'logs'), { recursive: true });

  async function run(executable, args, logName) {
    const logPath = join(work, 'out', 'logs', logName);
    let result;
    try {
      result = await runExecutable(executable, args, {
        cwd: work, env, windowsHide: true, encoding: 'buffer', maxBuffer: 4 * 1024 * 1024,
      });
    } catch (error) {
      const output = Buffer.concat([error.stdout ?? Buffer.alloc(0), error.stderr ?? Buffer.alloc(0)]);
      await writeFile(logPath, output.length ? output : error.message);
      const tail = output.toString('utf8').trim().split(/\r?\n/).slice(-12).join('\n');
      throw new Error(`${basename(executable)} failed. See ${logPath}.\n${tail || error.message}`, { cause: error });
    }
    await writeFile(logPath, Buffer.concat([result.stdout, result.stderr]));
  }

  const compileFlags = [
    '/nologo', '/c', '/O2', '/Og', '/Oi', '/Oy', '/G7', '/EHsc', '/MD', '/Gy', '/GR', '/W3',
    '/DWIN32', '/DNDEBUG', '/D_WINDOWS', '/D_USRDLL', '/DCVGAMECOREDLL_EXPORTS', '/DFINAL_RELEASE',
    `/I${join('sdk', 'Boost-1.32.0', 'include')}`,
    `/I${join('sdk', 'Python24', 'include')}`,
    `/Fp${join('out', 'CvGameCoreDLL.pch')}`,
  ];
  const precompileObject = join('out', '_precompile.obj');
  console.log('Compiling the precompiled header');
  await run(compiler, [
    ...compileFlags, '/YcCvGameCoreDLL.h', `/Fo${precompileObject}`, join('sdk', '_precompile.cpp'),
  ], 'precompile.txt');

  const jobs = Math.min(8, availableParallelism(), sources.length);
  const objects = sources.map((file) => join('out', file.slice(0, -4) + '.obj'));
  let nextSource = 0;
  let failure;
  console.log(`Compiling ${sources.length} object files using ${jobs} jobs`);
  await Promise.all(Array.from({ length: jobs }, async () => {
    while (!failure && nextSource < sources.length) {
      const index = nextSource++;
      const source = sources[index];
      try {
        await run(compiler, [
          ...compileFlags, '/YuCvGameCoreDLL.h', `/Fo${objects[index]}`, join('sdk', source),
        ], source.slice(0, -4) + '.txt');
      } catch (error) {
        failure ??= error;
      }
    }
  }));
  if (failure) throw failure;

  const response = join('out', 'objects.rsp');
  const dll = join('out', 'CvGameCoreDLL.dll');
  await writeFile(join(work, response), [precompileObject, ...objects].map((object) => `"${object}"\r\n`).join(''), 'ascii');
  console.log('Linking CvGameCoreDLL.dll');
  await run(linker, [
    '/nologo', '/DLL', '/OPT:REF', '/OPT:ICF', '/LARGEADDRESSAWARE', '/SUBSYSTEM:WINDOWS', '/MACHINE:X86',
    `/LIBPATH:${join('sdk', 'Python24', 'libs')}`,
    `/LIBPATH:${join('sdk', 'Boost-1.32.0', 'libs')}`,
    `/OUT:${dll}`, `@${response}`, 'boost_python-vc71-mt-1_32.lib', 'winmm.lib', 'user32.lib',
  ], 'link.txt');
  return join(work, dll);
}
