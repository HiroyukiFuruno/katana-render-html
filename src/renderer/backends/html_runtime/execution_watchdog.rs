use std::cell::{Cell, RefCell};
use std::rc::Rc;
use std::sync::mpsc;
use std::thread::{self, JoinHandle};

type Job = Box<dyn FnOnce() + Send>;

thread_local! {
    static CURRENT: RefCell<Option<Worker>> = const { RefCell::new(None) };
}

struct Worker {
    queue: mpsc::Sender<Job>,
    busy: Rc<Cell<bool>>,
}

struct RestoreWorker {
    previous: Option<Worker>,
    thread: Option<JoinHandle<()>>,
}

impl Drop for RestoreWorker {
    fn drop(&mut self) {
        drop(CURRENT.replace(self.previous.take()));
        if let Some(thread) = self.thread.take() {
            let _ = thread.join();
        }
    }
}

pub(super) fn with_worker<T>(operation: impl FnOnce() -> T) -> T {
    let (queue, jobs) = mpsc::channel::<Job>();
    let thread = thread::spawn(move || {
        for job in jobs {
            job();
        }
    });
    let previous = CURRENT.replace(Some(Worker {
        queue,
        busy: Rc::new(Cell::new(false)),
    }));
    let _restore = RestoreWorker {
        previous,
        thread: Some(thread),
    };
    operation()
}

pub(super) struct Lease(Rc<Cell<bool>>);

impl Drop for Lease {
    fn drop(&mut self) {
        self.0.set(false);
    }
}

pub(super) enum Completion {
    Thread(JoinHandle<()>),
    Shared(mpsc::Receiver<()>, Lease),
}

impl Completion {
    pub(super) fn wait(self) -> Result<(), ()> {
        match self {
            Self::Thread(thread) => thread.join().map_err(|_| ()),
            Self::Shared(done, _lease) => done.recv().map_err(|_| ()),
        }
    }
}

pub(super) fn start(job: impl FnOnce() + Send + 'static) -> Completion {
    let worker = CURRENT.with_borrow(|slot| {
        let worker = slot.as_ref()?;
        if worker.busy.replace(true) {
            return None;
        }
        Some((worker.queue.clone(), Lease(Rc::clone(&worker.busy))))
    });
    let Some((queue, lease)) = worker else {
        return Completion::Thread(thread::spawn(job));
    };
    let (done, wait) = mpsc::channel();
    let wrapped: Job = Box::new(move || {
        job();
        let _ = done.send(());
    });
    match queue.send(wrapped) {
        Ok(()) => Completion::Shared(wait, lease),
        Err(error) => Completion::Thread(thread::spawn(error.0)),
    }
}

#[cfg(test)]
mod tests {
    use super::{Completion, start, with_worker};
    use std::sync::mpsc;
    use std::thread;

    #[test]
    fn sequential_tasks_reuse_the_thread_but_overlapping_tasks_do_not() -> Result<(), &'static str>
    {
        with_worker(|| -> Result<(), &'static str> {
            let (first, first_id) = mpsc::channel();
            let (second, second_id) = mpsc::channel();
            let running = start(move || {
                let _ = first.send(thread::current().id());
            });
            let overlapping = start(move || {
                let _ = second.send(thread::current().id());
            });
            assert!(matches!(overlapping, Completion::Thread(_)));
            running.wait().map_err(|_| "first task")?;
            overlapping.wait().map_err(|_| "overlapping task")?;
            let first_thread = first_id.recv().map_err(|_| "first thread")?;
            assert_ne!(first_thread, second_id.recv().map_err(|_| "second thread")?);

            let (next, next_id) = mpsc::channel();
            let following = start(move || {
                let _ = next.send(thread::current().id());
            });
            assert!(matches!(following, Completion::Shared(..)));
            following.wait().map_err(|_| "next task")?;
            assert_eq!(
                first_thread,
                next_id.recv().map_err(|_| "following thread")?
            );
            Ok(())
        })?;
        assert!(matches!(start(|| {}), Completion::Thread(_)));
        Ok(())
    }
}
